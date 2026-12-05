from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged

from .test_receiving_stock import ReceivingStockFixture


@tagged("post_install", "-at_install")
class TestReceivingResolution(ReceivingStockFixture, TransactionCase):
    def _configure(self, **values):
        return self.env["gs25.receiving.resolution.policy"].create(dict(values, company_id=self.company.id))

    def _forward(self, receipt, kind="kd"):
        case = self._exceptions(receipt, kind)
        sequence = self.env["ir.sequence"]
        code = "gs25.receiving." + kind
        if not sequence.search_count([("company_id", "=", self.company.id), ("code", "=", code)], limit=1):
            sequence.create({"name": "RC4 " + kind, "company_id": self.company.id, "code": code,
                             "prefix": "RC4-%s-%s-" % (self.company.id, kind)})
        if kind == "sl":
            case.line_ids.write({"reason": "Đã ghi biên bản bàn giao fixture"})
        case.action_submit()
        case.with_user(self.manager).action_confirm()
        case.with_user(self.manager).action_forward()
        return case

    def _quoted(self, case, actor, operation, evidence=False, **values):
        operation_model = self.env["gs25.receiving.resolution.wizard"].with_user(actor)
        data = dict(values, case_id=case.id, operation=operation, version=case.resolution_version)
        data.setdefault("note", "Biên bản RC4 fixture")
        wizard = operation_model.create(data)
        if evidence:
            attachment = self.env["ir.attachment"].with_user(actor).create({
                "name": "Biên bản RC4 fixture.txt", "raw": b"RC4 fixture", "res_model": wizard._name,
                "res_id": wizard.id,
            })
            wizard.evidence_ids = [Command.link(attachment.id)]
        return wizard

    def _step(self, case, actor, operation, **kwargs):
        return self._quoted(case, actor, operation, **kwargs).action_confirm()

    def _propose(self, case, method, qty, evidence_type="posted"):
        actor = self.warehouse_user
        self._step(case, actor, "plan", proposed_method=method, line_id=case.line_ids.id,
                   quantity=qty, verification=evidence_type)
        return case.line_ids.plan_ids.sorted("id")[-1]

    def _agree(self, case, method, quantity):
        self._step(case, self.warehouse_user, "accept_dw")
        plan = self._propose(case, method, quantity)
        self._step(case, self.warehouse_user, "respond")
        self._step(case, self.manager, "agree")
        return plan

    def _quarantined(self, quantity=5, lot=None):
        config = self._layout()
        _, receipt, _ = self._prepared(quantity, quantity, 0, quantity,
                                         self.tracked if lot else None, lot, "match" if lot else "na")
        self._isolate(receipt, quantity)
        receipt.action_gs25_finalize_receipt()
        return config, receipt

    def _dw_hold(self):
        return self.env["stock.location"].create({
            "name": "DW nhận trả fixture", "location_id": self.dw.view_location_id.id, "usage": "internal",
            "company_id": self.company.id,
        })

    def test_rc4_a_dw_response_roles_versions_and_notifications(self):
        self._configure(response_minutes=1440, resolution_minutes=2880)
        _, receipt, _ = self._prepared(30, 25, 25, 0)
        sl = self._exceptions(receipt, "sl")
        self.assertFalse(sl.with_user(self.warehouse_user).has_access("read"))
        case = self._forward(receipt, "sl")
        self.assertTrue(case.with_user(self.warehouse_user).has_access("read"))
        self.assertEqual(case.response_due_at - case.forwarded_at, timedelta(days=1))
        self.assertEqual(case.resolution_due_at - case.forwarded_at, timedelta(days=2))
        with patch.object(fields.Datetime, "now", return_value=case.response_due_at + timedelta(minutes=1)):
            case.invalidate_recordset(["overdue"])
            self.assertTrue(case.overdue)
            self.assertEqual(case.state, "sent_dw")
        self._step(case, self.warehouse_user, "accept_dw")
        with self.assertRaises(ValidationError):
            self._step(case, self.warehouse_user, "request_info", note=" ")
        self._step(case, self.warehouse_user, "request_info", note="Đối chiếu lại biên bản")
        with self.assertRaises(AccessError):
            case.line_ids.with_user(self.warehouse_user).write({"note": "Chỉnh dữ liệu NVT"})
        self._step(case, self.employee, "supply_info", evidence=True)
        event = case.resolution_event_ids.filtered(lambda e: e.operation == "supply_info")
        self.assertTrue(event.evidence_ids.with_user(self.warehouse_user).has_access("read"))
        with self.assertRaises(AccessError):
            event.evidence_ids.with_user(self.employee).write({"public": True})
        with self.assertRaises(ValidationError):
            self._propose(case, "makeup", 5, "unshipped")
        old = self._propose(case, "reconcile", 5, "in_transit")
        self._step(case, self.warehouse_user, "respond")
        stale = self._quoted(case, self.manager, "agree")
        with self.assertRaises(AccessError):
            self._step(case, self.employee, "agree")
        with self.assertRaises(AccessError):
            self._step(case, self.warehouse_user, "agree")
        self._step(case, self.manager, "review")
        with self.assertRaisesRegex(ValidationError, "đã thay đổi"):
            stale.action_confirm()
        self.assertEqual((old.state, case.response_version), ("superseded", 2))
        plan = self._propose(case, "reconcile", 5, "in_transit")
        self._step(case, self.warehouse_user, "respond")
        self._step(case, self.manager, "agree")
        self.assertEqual(plan.state, "agreed")
        with self.assertRaises(ValidationError):
            self._step(case, self.employee, "start", plan_id=plan.id)
        with self.assertRaises(ValidationError):
            self._step(case, self.manager, "close")
        with self.assertRaises(ValidationError):
            case.with_user(self.manager)._gs25_apply_reason("cancel", "Không bỏ qua nghĩa vụ")
        self.assertEqual(self._quant(self.transit)[0], 30)
        self.assertEqual(self._quant(self.dw.lot_stock_id)[0], 0)
        receipt.action_gs25_finalize_receipt()
        self.assertEqual(self._quant(self.transit)[0], 5)
        self.assertEqual(self._quant(self.dw.lot_stock_id)[0], 0)
        notes = self.env["mail.message"].sudo().search([
            ("model", "=", case._name), ("res_id", "=", case.id), ("message_type", "=", "user_notification"),
        ])
        count = len(notes)
        with self.assertRaises(ValidationError):
            self._step(case, self.manager, "agree")
        self.assertEqual(self.env["mail.message"].sudo().search_count([
            ("model", "=", case._name), ("res_id", "=", case.id), ("message_type", "=", "user_notification"),
        ]), count)
        self.assertEqual(notes.partner_ids, (self.employee | self.manager | self.warehouse_user).partner_id)

    def test_rc4_b_native_return_partial_and_close(self):
        target = self._dw_hold()
        self._configure(dw_return_location_id=target.id)
        lot = self.lots[0]
        config, receipt = self._quarantined(5, lot)
        case = self._forward(receipt)
        self._step(case, self.warehouse_user, "accept_dw", note=False)
        first = self._propose(case, "return", 2)
        with self.assertRaisesRegex(ValidationError, "vượt"):
            self._propose(case, "return", 4)
        second = self._propose(case, "return", 3)
        self._step(case, self.warehouse_user, "respond")
        self._step(case, self.manager, "agree", note=False)
        with self.assertRaises(ValidationError):
            first.with_user(self.manager).write({"quantity": 1})
        self._step(case, self.employee, "start", plan_id=first.id, note=False)
        self.assertEqual((first.executed_qty, first.sudo().execution_picking_id.state), (0, "draft"))
        with self.assertRaises(ValidationError):
            first.sudo().execution_picking_id.button_validate()
        with self.assertRaises(ValidationError):
            self._step(case, self.employee, "start", plan_id=first.id)
        self._step(case, self.employee, "finish", plan_id=first.id, note=False)
        self.assertEqual((first.executed_qty, case.line_ids.remaining_qty), (2, 3))
        self.assertEqual(self._quant(config.rejected_id, self.tracked, lot), (3, 0))
        self.assertEqual(self._quant(target, self.tracked, lot), (2, 0))
        with self.assertRaises(ValidationError):
            self._step(case, self.manager, "close")
        self._step(case, self.employee, "start", plan_id=second.id)
        self._step(case, self.employee, "finish", plan_id=second.id)
        self._step(case, self.manager, "close", note=False)
        self.assertEqual(case.state, "closed")
        self.assertEqual(case.closed_by, self.manager)
        autogenerated = case.resolution_event_ids.filtered(lambda event: case.name in (event.note or ""))
        self.assertEqual(set(autogenerated.mapped("operation")), {"accept_dw", "agree", "start", "progress", "close"})
        self.assertTrue(all(event.actor_id and event.create_date for event in autogenerated))
        self.assertEqual(self._quant(target, self.tracked, lot), (5, 0))
        self.assertEqual(self._quant(config.rejected_id, self.tracked, lot), (0, 0))
        self.assertEqual(second.sudo().execution_picking_id.move_line_ids.lot_id, lot)
        print("RC4_EVIDENCE return", lot.name, config.rejected_id.complete_name, "5->0", target.complete_name,
              "0->5", (first | second).sudo().execution_picking_id.mapped("name"))

    def test_rc4_c_scrap_authority_reserved_and_done(self):
        config, receipt = self._quarantined(4, self.lots[0])
        case = self._forward(receipt)
        self._step(case, self.warehouse_user, "accept_dw")
        plan = self._propose(case, "scrap", 4)
        self._step(case, self.warehouse_user, "respond")
        with self.assertRaises(AccessError):
            self._step(case, self.manager, "agree")
        self.manager.group_ids = [Command.link(self.env.ref("stock.group_stock_user").id)]
        direct = self.env["stock.scrap"].with_user(self.manager).create({
            "product_id": self.tracked.id, "product_uom_id": self.tracked.uom_id.id,
            "lot_id": self.lots[0].id, "location_id": config.rejected_id.id, "scrap_qty": 1,
            "company_id": self.company.id,
        })
        with self.assertRaisesRegex(AccessError, "phương án Receiving"):
            direct.action_validate()
        self.assertEqual(direct.state, "draft")
        self._configure(scrap_approver_ids=[Command.link(self.manager.id)], scrap_executor_ids=[Command.link(self.manager.id)])
        self._step(case, self.manager, "agree")
        with self.assertRaises(AccessError):
            self._step(case, self.employee, "start", plan_id=plan.id, evidence=True)
        with self.assertRaises(ValidationError):
            self._step(case, self.manager, "start", plan_id=plan.id)
        self.env["stock.quant"]._update_reserved_quantity(
            self.tracked, config.rejected_id, 1, lot_id=self.lots[0],
        )
        with self.assertRaisesRegex(ValidationError, "Tồn thực tế khả dụng"):
            self._step(case, self.manager, "start", plan_id=plan.id, evidence=True)
        self.env["stock.quant"]._update_reserved_quantity(
            self.tracked, config.rejected_id, -1, lot_id=self.lots[0],
        )
        self._step(case, self.manager, "start", plan_id=plan.id, evidence=True)
        self.assertEqual((plan.state, plan.executed_qty, plan.sudo().execution_scrap_id.state), ("executed", 4, "done"))
        self.assertEqual(self._quant(config.rejected_id, self.tracked, self.lots[0]), (0, 0))
        print("RC4_EVIDENCE scrap", self.lots[0].name, config.rejected_id.complete_name, "4->0",
              plan.sudo().execution_scrap_id.name)

    def test_rc4_d_release_requires_fresh_qc_lot_expiry_and_evidence(self):
        config, receipt = self._quarantined(2, self.lots[0])
        self.nvt.lot_stock_id.name = "Tồn kho"
        self.manager.group_ids = [Command.link(self.env.ref("stock.group_stock_user").id)]
        self._configure(release_approver_ids=[Command.link(self.manager.id)],
                        release_executor_ids=[Command.link(self.manager.id)])
        case = self._forward(receipt)
        plan = self._agree(case, "release", 2)
        with self.assertRaisesRegex(ValidationError, "kiểm tra lại đạt"):
            self._step(case, self.manager, "start", plan_id=plan.id)
        self._step(case, self.manager, "reinspect", plan_id=plan.id, inspection_result="pass",
                   ownership_verified=False, evidence=True)
        with self.assertRaises(ValidationError):
            self._step(case, self.manager, "start", plan_id=plan.id)
        self._step(case, self.manager, "reinspect", plan_id=plan.id, inspection_result="pass",
                   ownership_verified=True, evidence=True)
        self._step(case, self.manager, "start", plan_id=plan.id)
        lot = self.lots[0]
        expiry = lot.expiration_date
        lot.expiration_date = fields.Datetime.now() - timedelta(days=1)
        with self.assertRaisesRegex(ValidationError, "hạn sử dụng"):
            self._step(case, self.manager, "finish", plan_id=plan.id)
        lot.expiration_date = expiry
        self._step(case, self.manager, "finish", plan_id=plan.id)
        self.assertEqual((receipt._gs25_current_quality().rejected_qty, lot.expiration_date), (2, expiry))
        self.assertEqual(self._quant(config.rejected_id, self.tracked, lot), (0, 0))
        self.assertEqual(self._quant(self.nvt.lot_stock_id, self.tracked, lot), (2, 0))
        if "gs25.date.check.record" in self.env:
            lot.invalidate_recordset(["gs25_nvt_quantity"])
            self.assertEqual(lot.gs25_nvt_quantity, 2)
        print("RC4_EVIDENCE release", lot.name, config.rejected_id.complete_name, "2->0",
              self.nvt.lot_stock_id.complete_name, "0->2", plan.sudo().execution_picking_id.name)

    def test_rc4_e_replacement_reuses_dx_and_rechecks_next_receipt(self):
        _config, receipt = self._quarantined(4, self.lots[0])
        self._configure(allow_replacement=True)
        case = self._forward(receipt)
        plan = self._agree(case, "replace", 4)
        source, target = self.dw.lot_stock_id, self.lots[1]
        self.env["stock.quant"]._update_available_quantity(self.tracked, source, 4, lot_id=target)
        self._step(case, self.warehouse_user, "start", plan_id=plan.id)
        incoming = plan.sudo().replacement_receipt_id
        self.assertEqual(incoming.gs25_proposal_id, receipt.sudo().gs25_proposal_id)
        self.assertEqual(incoming.gs25_resolution_plan_id, plan)
        self.assertEqual(plan.executed_qty, 0)
        self._step(case, self.warehouse_user, "finish", plan_id=plan.id)
        self.assertEqual(self._quant(self.nvt.lot_stock_id, self.tracked, target), (0, 0))
        with self.assertRaises(ValidationError):
            self._step(case, self.manager, "refresh", plan_id=plan.id)
        actual = self._start(incoming)
        self._count(actual, 4)
        actual.action_gs25_confirm_count()
        actual.action_gs25_prepare_quality()
        actual._gs25_current_quality().write(self._qc_values(3, 1, "match"))
        actual.action_gs25_confirm_quality()
        second_case = self._exceptions(actual, "kd")
        self.assertTrue(second_case)
        self.assertEqual(actual.sudo().gs25_resolution_plan_id, plan)
        self._isolate(actual, 1)
        actual.action_gs25_finalize_receipt()
        actual.action_gs25_store_accepted()
        self._step(case, self.manager, "refresh", plan_id=plan.id)
        self.assertEqual((plan.executed_qty, plan.state, case.line_ids.remaining_qty), (3, "superseded", 1))
        self.assertEqual(self._quant(self.nvt.lot_stock_id, self.tracked, target), (3, 0))
        self.assertEqual(actual._gs25_current_quality().lot_id, target)
        self.assertEqual(second_case.line_ids.lot_id, target)

    def test_rc4_f_sl_kd_overlap_and_custody_do_not_create_stock(self):
        _, receipt, _ = self._prepared(30, 35, 33, 2)
        self._isolate(receipt, 2, overlap=2)
        receipt.action_gs25_finalize_receipt()
        sl = self._forward(receipt, "sl")
        kd = self._forward(receipt, "kd")
        self._step(sl, self.warehouse_user, "accept_dw")
        self._step(kd, self.warehouse_user, "accept_dw")
        with self.assertRaisesRegex(ValidationError, "vượt"):
            self._propose(sl, "hold", 5, "custody")
        self._propose(sl, "hold", 3, "custody")
        wrong_plan = self._propose(kd, "return", 2, "custody")
        self._step(kd, self.warehouse_user, "respond")
        self._step(kd, self.manager, "agree")
        with self.assertRaisesRegex(ValidationError, "Chưa có tồn cách ly"):
            self._step(kd, self.employee, "start", plan_id=wrong_plan.id)
        self.assertEqual((sl.line_ids._gs25_rc4_capacity(), sl.line_ids.remaining_qty), (3, 5))
        self.assertEqual((wrong_plan.executed_qty, wrong_plan.execution_picking_id.id), (0, False))
        self.assertEqual(self._quant(self.transit), (0, 0))
        self.assertEqual(self._quant(self.nvt.wh_input_stock_loc_id), (30, 30))

    def test_rc4_g_review_cancels_unposted_picking_and_preserves_versions(self):
        cfg, receipt = self._quarantined(4)
        self._configure(dw_return_location_id=self._dw_hold().id)
        case = self._forward(receipt)
        plan = self._agree(case, "return", 3)
        self._step(case, self.employee, "start", plan_id=plan.id)
        stock = plan.sudo().execution_picking_id
        wizard = self._quoted(case, self.employee, "finish", plan_id=plan.id)
        self._step(case, self.manager, "review")
        self.assertEqual((plan.state, plan.executed_qty, stock.state), ("superseded", 0, "cancel"))
        self.assertEqual(case.response_version, 2)
        with self.assertRaisesRegex(ValidationError, "đã thay đổi"):
            wizard.action_confirm()
        self.assertEqual(self._quant(cfg.rejected_id), (4, 0))
        self.assertTrue(case.resolution_event_ids.filtered(lambda e: e.operation == "review"))

    def test_rc4_h_open_inbound_blocks_duplicate_replacement_and_company_isolation(self):
        _, receipt = self._quarantined(2)
        policy = self._configure(allow_replacement=True)
        case = self._forward(receipt)
        plan = self._agree(case, "replace", 2)
        origin = receipt.sudo()
        picking = self.env["stock.picking"].create({
            "picking_type_id": self.dw.out_type_id.id, "location_id": self.dw.lot_stock_id.id,
            "location_dest_id": origin.location_id.id, "gs25_proposal_id": origin.gs25_proposal_id.id,
        })
        self.env["stock.move"].create({
            "picking_id": picking.id, "product_id": self.product.id, "product_uom": self.product.uom_id.id,
            "product_uom_qty": 2, "location_id": picking.location_id.id, "location_dest_id": picking.location_dest_id.id,
            "gs25_proposal_id": origin.gs25_proposal_id.id, "company_id": self.company.id,
        })
        with self.assertRaisesRegex(ValidationError, "Backorder đang mở"):
            self._step(case, self.warehouse_user, "start", plan_id=plan.id)
        self.assertFalse(plan.sudo().execution_picking_id)
        with self.assertRaises(AccessError):
            policy.with_user(self.manager).write({"allow_replacement": True})
        other = self.env["res.company"].create({"name": "RC4 outside fixture"})
        outsider = self.env["res.users"].create({
            "name": "Kho ngoài phạm vi RC4", "login": "fixture_rc4_other", "company_id": other.id,
            "company_ids": [Command.set(other.ids)],
            "group_ids": [Command.link(self.env.ref("gs25_receiving.group_receiving_warehouse").id)],
        })
        external_case = case.with_user(outsider).with_context(allowed_company_ids=other.ids)
        self.assertFalse(external_case.has_access("read"))
        with self.assertRaises(AccessError):
            external_case.action_rc4_accept()

    def test_rc4_i_manual_makeup_keeps_original_transit_and_one_forecast(self):
        _, receipt, _ = self._prepared(30, 25, 25, 0)
        receipt.action_gs25_finalize_receipt()
        receipt.action_gs25_store_accepted()
        case = self._forward(receipt, "sl")
        self._step(case, self.warehouse_user, "accept_dw")
        plan = self._propose(case, "makeup", 5, "in_transit")
        self._step(case, self.warehouse_user, "respond")
        self._step(case, self.manager, "agree")
        with self.assertRaisesRegex(ValidationError, "Giao bổ sung thủ công"):
            self._step(case, self.warehouse_user, "start", plan_id=plan.id, evidence=True)
        self._configure(allow_makeup=True)
        with self.assertRaises(ValidationError):
            self._step(case, self.warehouse_user, "start", plan_id=plan.id)
        self.env["stock.quant"]._update_available_quantity(self.product, self.dw.lot_stock_id, 5)
        stock_product = self.product.with_context(location=self.nvt.lot_stock_id.id)
        self.assertEqual(stock_product.virtual_available, 25)
        self._step(case, self.warehouse_user, "start", plan_id=plan.id, evidence=True)
        stock_product.invalidate_recordset(["virtual_available"])
        self.assertEqual(stock_product.virtual_available, 30)
        incoming = plan.sudo().replacement_receipt_id
        self.assertEqual(incoming.gs25_resolution_kind, "makeup_in")
        self.assertEqual(incoming.gs25_proposal_id, receipt.sudo().gs25_proposal_id)
        with self.assertRaises(ValidationError):
            self._step(case, self.warehouse_user, "start", plan_id=plan.id, evidence=True)
        self._step(case, self.warehouse_user, "finish", plan_id=plan.id)
        actual = self._start(incoming)
        self._count(actual, 5)
        actual.action_gs25_confirm_count()
        actual.action_gs25_prepare_quality()
        actual._gs25_current_quality().write(self._qc_values(5))
        actual.action_gs25_confirm_quality()
        actual.action_gs25_finalize_receipt()
        actual.action_gs25_store_accepted()
        self._step(case, self.manager, "refresh", plan_id=plan.id)
        self.assertEqual((plan.executed_qty, plan.state), (5, "executed"))
        self.assertEqual(self._quant(self.nvt.lot_stock_id), (30, 0))
        self.assertEqual(self._quant(self.transit)[0], 5)
        with self.assertRaisesRegex(ValidationError, "nghĩa vụ"):
            self._step(case, self.manager, "close")
        print("RC4_EVIDENCE makeup", "transit 5->5", "NVT/Stock 25->30",
              plan.sudo().execution_picking_id.name, incoming.name)
