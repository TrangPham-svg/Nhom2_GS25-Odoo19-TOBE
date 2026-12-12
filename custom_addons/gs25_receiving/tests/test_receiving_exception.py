from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged

from .test_receiving import ReceivingFixture


@tagged("post_install", "-at_install")
class TestReceivingException(ReceivingFixture, TransactionCase):
    def test_w10_rc02_video_gate_scope_and_immutable_submission(self):
        sequences = self._exception_sequences()
        _, receipt, _ = self._exception_receipt(13, 11)
        case = receipt.gs25_exception_ids
        line = case._gs25_current_lines()
        line.reason = "Thiếu hai đơn vị khi kiểm đếm."
        with self.assertRaisesRegex(ValidationError, "Cần video kiểm đếm"):
            case.action_submit()
        self.assertEqual((case.state, case.name, sequences[0].number_next_actual), ("draft", False, 1))
        with self.assertRaisesRegex(ValidationError, "MP4"), self.env.cr.savepoint():
            self._attach_count_video(receipt, b"Dong van ban gia lap ten tep video")

        _, other_receipt, _ = self._exception_receipt(8, 7)
        other = self._attach_count_video(other_receipt)
        with self.assertRaises(AccessError):
            line.evidence_ids = [Command.link(other.id)]
        file = self._attach_count_video(receipt)
        native_dw = self.warehouse_user
        native_dw.group_ids = [Command.link(self.env.ref("stock.group_stock_user").id)]
        self.assertFalse(file.with_user(native_dw).has_access("read"))
        self.assertTrue(file.with_user(self.manager).has_access("read"))
        case.action_submit()
        self.assertEqual((file.res_model, file.res_id, file.mimetype), (case._name, case.id, "video/webm"))
        self.assertEqual(case.submission_history[-1]["count_video_ids"], [file.id])
        self.assertEqual(receipt.gs25_count_video_ids, file)
        self.assertFalse(file.with_user(native_dw).has_access("read"))
        with self.assertRaises(AccessError):
            file.write({"public": True})
        with self.assertRaises(AccessError):
            file.unlink()
        case.with_user(self.manager).action_confirm()
        case.with_user(self.manager).action_forward()
        self.assertTrue(file.with_user(native_dw).has_access("read"))
        self.assertEqual(file.with_user(native_dw).raw, file.raw)

    def _exception_sequences(self):
        return self.env["ir.sequence"].create([{
            "name": "RC2 fixture " + kind, "code": "gs25.receiving." + kind.lower(),
            "prefix": kind + "-TEST-", "company_id": self.company.id,
        } for kind in ("SL", "KD")])

    def _exception_receipt(self, shipped, counted):
        dispatch, receipt, move = self._chain([(shipped, None)])
        receipt = self._start(receipt)
        self._count(receipt, counted)
        receipt.action_gs25_confirm_count()
        return dispatch, receipt, move

    def _exception_qc(self, receipt, accepted, refused):
        receipt.action_gs25_prepare_quality()
        receipt._gs25_current_quality().write(self._qc_values(accepted, refused))
        receipt.action_gs25_confirm_quality()
        return receipt.gs25_exception_ids.filtered(lambda case: case.kind == "kd")

    def _submit_sl(self, case, reason="Đối chiếu cùng biên bản giao hàng"):
        case._gs25_current_lines().write({"reason": reason})
        if not (case.picking_id.gs25_count_video_ids or case.gs25_submitted_video_ids):
            self._attach_count_video(case.picking_id)
        case.action_submit()

    def test_rc2_a_shortage_and_rejection_are_independent(self):
        dispatch, receipt, move = self._exception_receipt(30, 25)
        sl = receipt.gs25_exception_ids
        self.assertEqual((sl.kind, sl.line_ids.kind, sl.line_ids.quantity), ("sl", "shortage", 5))
        self.assertEqual(sl.dispatch_ids, dispatch)
        self.assertEqual(sl.proposal_id, move.sudo().gs25_proposal_id)
        self.assertEqual(sl.action_receipt()["res_id"], receipt.id)
        self.assertEqual(sl.action_dispatch()["domain"], [("id", "in", dispatch.ids)])
        self.assertEqual(sl.action_counts()["domain"][-1], ("revision", "=", 1))
        kd = self._exception_qc(receipt, 22, 3)
        self.assertEqual((kd.kind, kd.line_ids.quantity, kd.line_ids.accepted_qty), ("kd", 3, 22))
        self.assertEqual(kd.line_ids.count_line_id, sl.line_ids.count_line_id)
        with self.assertRaises(ValidationError):
            receipt.action_gs25_confirm_count()
        with self.assertRaises(ValidationError):
            receipt.action_gs25_confirm_quality()
        self.assertEqual(len(receipt.gs25_exception_ids), 2)
        receipt.with_user(self.manager).action_gs25_sync_exceptions()
        self.assertEqual(len(receipt.gs25_exception_ids), 2)

    def test_rc2_b_overlap_and_physical_isolation(self):
        _, receipt, _ = self._exception_receipt(30, 35)
        sl = receipt.gs25_exception_ids
        self.assertEqual((sl.line_ids.kind, sl.line_ids.quantity), ("excess", 5))
        kd = self._exception_qc(receipt, 33, 2)
        line = kd.line_ids
        self.assertEqual(line.overlap_status, "pending")
        loc = self.dw.lot_stock_id | self.transit | self.nvt.wh_input_stock_loc_id | self.nvt.lot_stock_id
        quant = self.env["stock.quant"]
        before = quant.search_read([("location_id", "in", loc.ids)], ["quantity", "reserved_quantity"])
        action = line.action_isolate()
        Wizard = self.env[action["res_model"]].with_user(self.employee).with_context(**action["context"])
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            Wizard.create({"quantity": 5}).action_confirm()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            Wizard.create({"quantity": 2, "overlap_known": True, "overlap_qty": 3, "note": "Đối chiếu"}).action_confirm()
        Wizard.create({"quantity": 2, "overlap_known": True, "overlap_qty": 2, "note": "Hai đơn vị cùng kiện"}).action_confirm()
        self.assertEqual((line.isolated_qty, line.overlap_qty, line.overlap_status), (2, 2, "verified"))
        self.assertEqual(line.stock_isolation_state, "pending")
        self.assertEqual(line.isolated_by, self.employee)
        self.assertEqual(quant.search_read([("location_id", "in", loc.ids)], ["quantity", "reserved_quantity"]), before)
        with self.assertRaises(ValidationError):
            receipt.sudo().button_validate()

    def test_ux28_partial_full_duplicate_and_audited_correction(self):
        _, receipt, _ = self._exception_receipt(10, 10)
        case = self._exception_qc(receipt, 8, 2)
        line = case.line_ids.with_user(self.employee)
        action = line.action_isolate()
        Wizard = self.env[action["res_model"]].with_user(self.employee)
        Wizard.with_context(**action["context"]).create({"quantity": 1}).action_confirm()
        self.assertTrue(line.can_isolate)
        stale = line.action_isolate()
        self.assertEqual(stale["context"]["default_quantity"], 2)
        second = Wizard.with_context(**stale["context"])
        with self.assertRaisesRegex(ValidationError, "không vượt"):
            second.create({"quantity": 3, "note": "Số lượng vượt"}).action_confirm()
        duplicate = second.create({"quantity": 2, "note": "Tách nốt một đơn vị"})
        duplicate.action_confirm()
        self.assertFalse(line.can_isolate)
        self.assertTrue(line.can_adjust_isolation)
        with self.assertRaises(ValidationError):
            line.action_isolate()
        with self.assertRaises(ValidationError):
            duplicate.action_confirm()
        correction = Wizard.with_context(**line.action_adjust_isolation()["context"])
        with self.assertRaisesRegex(ValidationError, "Không có thay đổi"):
            correction.create({"note": "Cùng số lượng"}).action_confirm()
        with self.assertRaisesRegex(ValidationError, "Cần giải trình"):
            correction.create({"quantity": 1}).action_confirm()
        correction.create({"quantity": 1, "note": "Kiểm lại còn một đơn vị tách riêng"}).action_confirm()
        self.assertEqual(line.isolated_qty, 1)
        self.assertTrue(line.can_isolate)
        history = case.message_ids.filtered(lambda msg: "Cách ly vật lý dòng" in (msg.body or ""))
        self.assertEqual(len(history), 3)

    def test_rc2_c_multiple_shipments_matching_and_wrong_products(self):
        proposal = self._proposal(self.product, 30)
        _, shipment1, _ = self._chain([(20, None)], proposal=proposal)
        _, shipment2, _ = self._chain([(10, None)], proposal=proposal)
        shipment1, shipment2 = self._start(shipment1), self._start(shipment2)
        self._count(shipment1, 20)
        shipment1.action_gs25_confirm_count()
        self.assertFalse(shipment1.gs25_exception_ids)
        self.assertFalse(self._exception_qc(shipment1, 20, 0))
        self._count(shipment2, 8)
        shipment2.action_gs25_confirm_count()
        case = shipment2.gs25_exception_ids
        self.assertEqual((case.line_ids.shipped_qty, case.line_ids.ordered_qty, case.line_ids.quantity), (10, 30, 2))
        _, wrong, _ = self._chain([(12, None)], proposal=proposal)
        wrong = self._start(wrong)
        wrong._gs25_current_count().write({"actual_product_id": self.other.id, "counted_qty": 10, "is_counted": True})
        self.env["gs25.receiving.count.line"].with_user(self.employee).create({
            "picking_id": wrong.id, "actual_product_id": self.product.id, "counted_qty": 2, "is_counted": True,
        })
        wrong.action_gs25_confirm_count()
        self.assertEqual({line.kind: line.quantity for line in wrong.gs25_exception_ids.line_ids}, {"wrong": 10, "extra": 2})

    def test_rc2_e_multiple_lots_reasons_and_unknown_lot(self):
        _, receipt, _ = self._chain([(10, self.lots[0]), (8, self.lots[1]), (4, self.lots[2])], product=self.tracked)
        receipt = self._start(receipt)
        for line in receipt._gs25_current_count():
            line.write({"is_counted": True, "counted_qty": line.shipped_qty})
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        for line in receipt._gs25_current_quality():
            if line.lot_id == self.lots[0]:
                line.write(self._qc_values(10, 0, "match"))
            elif line.lot_id == self.lots[1]:
                line.write(dict(self._qc_values(0, 8, "match"), reason_ids=[Command.set([
                    self.env.ref("gs25_receiving.quality_reason_condition").id,
                    self.env.ref("gs25_receiving.quality_reason_packaging").id,
                ])]))
            else:
                line.write(dict(self._qc_values(0, 4, "missing"), note="Chưa đối chiếu được nhãn lô"))
        receipt.action_gs25_confirm_quality()
        all_lines = receipt.gs25_exception_ids.line_ids
        self.assertEqual(len(all_lines), 2)
        known = all_lines.filtered("lot_id")
        unknown = all_lines - known
        self.assertEqual((known.lot_id, known.quantity, len(known.quality_reason_ids)), (self.lots[1], 8, 2))
        self.assertEqual((unknown.quantity, unknown.hold_kind), (4, "verify"))
        self.assertFalse(unknown.lot_id)
        self.assertTrue(known.expiration_snapshot)

    def test_rc2_workflow_numbering_notifications_roles_and_audit(self):
        sl_sequence, kd_sequence = self._exception_sequences()
        _, receipt, _ = self._exception_receipt(10, 8)
        sl = receipt.gs25_exception_ids
        self.assertFalse(sl.name)
        self.assertIn(str(sl.id), sl.display_name)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            sl.action_submit()
        self.assertEqual(sl_sequence.number_next_actual, 1)
        dw_case = sl.with_user(self.warehouse_user)
        self.assertFalse(dw_case.has_access("read"))
        self.assertFalse(sl.line_ids.with_user(self.warehouse_user).has_access("read"))
        outsider_company = self.env["res.company"].create({"name": "RC2 ngoài phạm vi"})
        outsider = self.env["res.users"].create({
            "name": "RC2 ngoài phạm vi", "login": "rc2_outsider_fixture", "company_id": outsider_company.id,
            "company_ids": [Command.set(outsider_company.ids)],
            "group_ids": [Command.link(self.env.ref("gs25_receiving.group_receiving_warehouse").id)],
        })
        self._submit_sl(sl, "Kết quả gửi lần đầu")
        self.assertEqual(sl.name, "SL-TEST-1")
        first = sl.first_submitted_at
        with self.assertRaises(ValidationError):
            sl.action_submit()
        with self.assertRaises(AccessError):
            sl.action_confirm()
        with self.assertRaises(AccessError):
            sl.with_user(self.manager).write({"name": "SL-FAKE"})
        with self.assertRaises(AccessError):
            sl.unlink()
        managed = sl.with_user(self.manager)
        action = managed.action_supplement()
        wizard = self.env[action["res_model"]].with_user(self.manager).with_context(**action["context"])
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            wizard.create({"reason": " "}).action_confirm()
        wizard.create({"reason": "Cần đối chiếu thêm"}).action_confirm()
        self._submit_sl(sl, "Đã bổ sung kết quả")
        self.assertEqual((sl.name, sl.first_submitted_at, len(sl.submission_history)), ("SL-TEST-1", first, 2))
        self.assertEqual(sl.submission_history[0]["lines"][0]["reason"], "Kết quả gửi lần đầu")
        self.assertEqual(sl_sequence.number_next_actual, 2)
        managed.action_confirm()
        self.assertFalse(dw_case.has_access("read"))
        managed.action_forward()
        self.assertTrue(dw_case.has_access("read"))
        self.assertFalse(sl.with_user(outsider).with_context(allowed_company_ids=outsider_company.ids).has_access("read"))
        with self.assertRaises(AccessError):
            dw_case.action_confirm()
        with self.assertRaises(AccessError):
            sl.line_ids.with_user(self.warehouse_user).write({"reason": "Không hợp lệ"})
        with self.assertRaises(ValidationError):
            managed.action_forward()
        with self.assertRaises(ValidationError):
            receipt.with_user(self.manager)._gs25_reopen_receiving("recount", "Đã chuyển DW")
        notifications = self.env["mail.message"].sudo().search([
            ("model", "=", sl._name), ("res_id", "=", sl.id), ("message_type", "=", "user_notification"),
        ], order="id")
        self.assertEqual([msg.partner_ids for msg in notifications], [
            self.manager.partner_id, self.employee.partner_id, self.manager.partner_id, self.warehouse_user.partner_id,
        ])
        self.assertTrue(all("/odoo/action-" in msg.body and sl.name in msg.body for msg in notifications))
        kd = self._exception_qc(receipt, 6, 2)
        kd.action_submit()
        self.assertEqual(kd.name, "KD-TEST-1")
        self.assertEqual(kd_sequence.number_next_actual, 2)
        kd.with_user(self.manager).action_confirm()
        kd.with_user(self.manager).action_forward()
        self.assertEqual(kd.with_user(self.warehouse_user).state, "sent_dw")
        with self.assertRaises(ValidationError):
            receipt.with_user(self.manager)._gs25_reopen_receiving("quality", "Hồ sơ KĐ đã chuyển DW")

    def test_rc2_d_recount_and_qc_resync_preserve_history(self):
        self._exception_sequences()
        _, receipt, _ = self._exception_receipt(30, 25)
        sl = receipt.gs25_exception_ids
        self._submit_sl(sl)
        old_code = sl.name
        sl.with_user(self.manager).action_confirm()
        kd = self._exception_qc(receipt, 22, 3)
        kd.action_submit()
        receipt.with_user(self.manager)._gs25_reopen_receiving("quality", "Kiểm lại số hàng lỗi")
        self.assertTrue(kd.stale)
        with self.assertRaises(ValidationError):
            kd.with_user(self.manager).action_confirm()
        self._exception_qc(receipt, 24, 1)
        self.assertEqual((kd.state, kd._gs25_current_lines().quantity, len(kd.line_ids)), ("supplement", 1, 2))
        receipt.with_user(self.manager)._gs25_reopen_receiving("recount", "Đếm lại cùng người giao")
        self.assertTrue(sl.stale)
        self.assertTrue(kd.stale)
        with self.assertRaises(ValidationError):
            sl.action_submit()
        self._count(receipt, 28)
        receipt.action_gs25_confirm_count()
        self.assertEqual((sl.name, sl._gs25_current_lines().quantity, len(sl.line_ids)), (old_code, 2, 2))
        self.assertIn(5, sl.line_ids.mapped("quantity"))
        self.assertFalse(sl.stale)
        self.assertTrue(kd.stale)
        self._submit_sl(sl)
        self.assertEqual(sl.name, old_code)
        with self.assertRaises(ValidationError):
            sl.with_user(self.manager)._gs25_apply_reason("cancel", "Vẫn còn thiếu hai")

    def test_rc2_cancellation_requires_resolved_source(self):
        self._exception_sequences()
        _, receipt, _ = self._exception_receipt(10, 10)
        kd = self._exception_qc(receipt, 7, 3)
        kd.action_submit()
        with self.assertRaises(ValidationError):
            kd.with_user(self.manager)._gs25_apply_reason("cancel", "Còn hàng không đạt")
        receipt.with_user(self.manager)._gs25_reopen_receiving("quality", "Đối chiếu sai kết quả thử nghiệm")
        self._exception_qc(receipt, 10, 0)
        kdm = kd.with_user(self.manager)
        self.assertTrue(kdm.can_cancel)
        kdm._gs25_apply_reason("cancel", "Kết quả QC hiện hành đã xác minh toàn bộ đạt")
        self.assertEqual((kd.state, len(kd.line_ids), kd.line_ids.quantity), ("cancelled", 1, 3))
        self.assertTrue(kd.name)
        self.assertTrue(kd.cancelled_at)
        self.assertEqual(kd.cancelled_by, self.manager)

    def test_rc2_plans_quantities_and_unimplemented_execution(self):
        _, receipt, _ = self._exception_receipt(10, 5)
        line = receipt.gs25_exception_ids.line_ids
        Plan = self.env["gs25.receiving.exception.plan"]
        vals = {"line_id": line.id, "method": "makeup", "quantity": 3}
        with self.assertRaises(AccessError):
            Plan.with_user(self.employee).create(vals)
        plan = Plan.with_user(self.manager).create(vals)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            Plan.with_user(self.manager).create(vals)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            plan.write({"quantity": 10})
        with self.assertRaises(AccessError):
            plan.write({"state": "executed", "executed_qty": 3})
        with self.assertRaises(AccessError):
            receipt.gs25_exception_ids.write({"state": "completed"})
        self.assertEqual((line.allocated_qty, line.unallocated_qty, line.executed_qty, line.remaining_qty), (3, 2, 0, 5))
        self.assertEqual(plan.state, "proposed")
        self.assertFalse(plan.execution_picking_id)

    def test_rc2_quarantine_reference_outside_sales_tree(self):
        Location = self.env["stock.location"]
        config = self.env["gs25.receiving.quarantine.config"].with_user(self.manager)
        root = Location.create({"name": "Cách ly RC2 fixture", "usage": "view",
                                "company_id": self.company.id, "location_id": self.nvt.view_location_id.id})
        values = {"usage": "internal", "company_id": self.company.id, "location_id": root.id}
        rejected, verify = Location.create([dict(values, name=name) for name in ("Không đạt", "Chờ xác minh")])
        config.create({"company_id": self.company.id, "root_id": root.id,
                       "rejected_id": rejected.id, "verification_id": verify.id})
        root.location_id = self.nvt.lot_stock_id
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            config.search([("company_id", "=", self.company.id)]).write({"root_id": root.id})
        self.assertEqual(rejected.location_id, root)

    def test_rc2_expired_goods_cannot_plan_release(self):
        _, receipt, _ = self._chain([(5, self.lots[0])], product=self.tracked)
        # Hàng có thể hết hạn khi chuyến đã rời kho tổng.
        self.lots[0].expiration_date = fields.Datetime.now() - timedelta(days=1)
        receipt = self._start(receipt)
        self._count(receipt, 5)
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        receipt._gs25_current_quality().write(dict(self._qc_values(0, 5, "pending"), note="Cần kiểm lại mã"))
        receipt.action_gs25_confirm_quality()
        line = receipt.gs25_exception_ids.line_ids
        with self.assertRaises(ValidationError):
            self.env["gs25.receiving.exception.plan"].with_user(self.manager).create({
                "line_id": line.id, "method": "release", "quantity": 5,
            })

    def test_rc2_private_attachments_and_chatter(self):
        self._exception_sequences()
        _, receipt, _ = self._exception_receipt(10, 8)
        sl = receipt.gs25_exception_ids
        line = sl.line_ids
        Attachment = self.env["ir.attachment"].with_user(self.employee)
        values = {"name": "Bằng chứng RC2.txt", "raw": b"rc2 fixture", "res_model": line._name, "res_id": line.id}
        with self.assertRaises(AccessError):
            Attachment.create(dict(values, public=True))
        attachment = Attachment.create(values)
        line.write({"evidence_ids": [Command.link(attachment.id)]})
        self.assertFalse(attachment.with_user(self.warehouse_user).has_access("read"))
        with self.assertRaises(AccessError):
            attachment.write({"public": True})
        with self.assertRaises(AccessError):
            sl.message_post(body="Không phải sự kiện đã xác nhận")
        self._submit_sl(sl)
        with self.assertRaises(AccessError):
            Attachment.create(values)
        with self.assertRaises(AccessError):
            attachment.unlink()
        sl.with_user(self.manager).action_confirm()
        sl.with_user(self.manager).action_forward()
        self.assertTrue(attachment.with_user(self.warehouse_user).has_access("read"))
        kd = self._exception_qc(receipt, 5, 3)
        action = kd.line_ids.action_isolate()
        wizard = self.env[action["res_model"]].with_user(self.employee).with_context(**action["context"]).create({})
        physical = Attachment.create(dict(values, res_model=wizard._name, res_id=wizard.id))
        wizard.evidence_ids = [Command.link(physical.id)]
        wizard.action_confirm()
        self.assertEqual(kd.line_ids.isolation_evidence_ids, physical)
        self.assertEqual((physical.res_model, physical.res_id), (kd.line_ids._name, kd.line_ids.id))
