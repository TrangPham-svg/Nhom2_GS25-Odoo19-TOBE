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
            self._attach_count_video(case.picking_id)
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

    def test_w10_rc01_missing_shipment_separate_from_receipt_discrepancy(self):
        _, receipt, _ = self._chain([(13, None)], proposal=self._proposal(self.product, 15))
        receipt = self._start(receipt)
        count = self._count(receipt, 11)
        receipt.action_gs25_confirm_count()
        self.assertEqual((count.ordered_qty, count.shipped_qty, count.counted_qty, count.dx_unshipped_qty),
                         (15, 13, 11, 2))
        case = self._exceptions(receipt, "sl")
        self.assertEqual(case.line_ids.quantity, 2)
        receipt.action_gs25_prepare_quality()
        receipt._gs25_current_quality().write(self._qc_values(11))
        receipt.action_gs25_confirm_quality()
        receipt.action_gs25_finalize_receipt()
        receipt.action_gs25_store_accepted()
        self.assertEqual(case.state, "draft")
        self.assertEqual((self._quant(self.transit), self._quant(self.nvt.lot_stock_id)), ((2, 0), (11, 0)))
        forecast = self.nvt._gs25_qualified_forecast(self.product)[self.product.id]
        self.assertEqual((forecast["eligible"], forecast["incoming"], forecast["forecast"]), (11, 0, 11))

    def test_w10_rc01_unresolved_and_verified_physical_causes_keep_transit(self):
        for cause in ("unknown", "document_overstated", "transport_loss"):
            with self.subTest(cause=cause):
                _, receipt, _ = self._prepared(13, 11, 11, 0)
                receipt.action_gs25_finalize_receipt()
                receipt.action_gs25_store_accepted()
                case = self._forward(receipt, "sl")
                self._step(case, self.warehouse_user, "accept_dw")
                plan = self._propose(case, "reconcile", 2, cause)
                if cause != "unknown":
                    with self.assertRaisesRegex(ValidationError, "biên bản"):
                        self._step(case, self.warehouse_user, "respond")
                self._step(case, self.warehouse_user, "respond", evidence=cause != "unknown")
                self._step(case, self.manager, "agree")
                before = self._quant(self.transit)
                with self.assertRaises(AccessError if cause == "document_overstated" else ValidationError):
                    self._step(case, self.manager, "start", plan_id=plan.id, evidence=True)
                with self.assertRaisesRegex(ValidationError, "nghĩa vụ"):
                    self._step(case, self.manager, "close")
                self.assertEqual(case.state, "handling")
                self.assertFalse(plan.sudo().execution_picking_id | plan.sudo().replacement_receipt_id)
                self.assertFalse(plan.sudo().execution_scrap_id)
                self.assertEqual(case.line_ids.remaining_qty, 2)
                self.assertEqual(self._quant(self.transit), before)

    def _overstated_dispatch(self, quantities):
        lot = self.lots[0]
        dispatch, receipt, _ = self._prepared(13, 11, 11, 0, self.tracked, lot, "match")
        receipt.action_gs25_finalize_receipt()
        receipt.action_gs25_store_accepted()
        case = self._forward(receipt, "sl")
        self._step(case, self.warehouse_user, "accept_dw")
        plans = [self._propose(case, "reconcile", qty, "document_overstated") for qty in quantities]
        self._step(case, self.warehouse_user, "respond", evidence=True)
        self._step(case, self.manager, "agree")
        return dispatch, case, plans, lot

    def _enable_dw_stock_role(self):
        self.warehouse_user.group_ids = [
            Command.link(self.env.ref("gs25_replenishment.group_gs25_replenishment_central").id),
        ]

    def test_w10_rc01b_partial_corrections_exact_lot_and_traceability(self):
        dispatch, case, plans, lot = self._overstated_dispatch([1, 1])
        stock = lambda: tuple(self._quant(loc, self.tracked, lot) for loc in
                              (self.dw.lot_stock_id, self.transit, self.nvt.lot_stock_id))
        expiration = lot.expiration_date
        self.assertEqual(stock(), ((0, 0), (2, 0), (11, 0)))
        self.assertFalse(plans[0].with_user(self.warehouse_user).can_start_stock)
        with self.assertRaises(AccessError):
            self._step(case, self.warehouse_user, "start", plan_id=plans[0].id, evidence=True)
        self._enable_dw_stock_role()
        self.assertTrue(plans[0].with_user(self.warehouse_user).can_start_stock)
        self.assertFalse(plans[0].with_user(self.manager).can_start_stock)
        with self.assertRaises(ValidationError):
            self._step(case, self.warehouse_user, "start", plan_id=plans[0].id)
        outdated = self._quoted(case, self.warehouse_user, "start", plan_id=plans[0].id, evidence=True)
        for index, plan in enumerate(plans, 1):
            self._step(case, self.warehouse_user, "start", plan_id=plan.id, evidence=True)
            correction = plan.execution_picking_id
            self.assertEqual((plan.state, plan.executed_qty, correction.state), ("executed", 1, "done"))
            self.assertEqual(correction.return_id, dispatch)
            self.assertEqual(correction.move_ids.origin_returned_move_id, dispatch.move_ids)
            self.assertEqual(correction.move_line_ids.lot_id, lot)
            self.assertEqual(correction.move_ids.product_uom, self.tracked.uom_id)
            self.assertEqual(lot.expiration_date, expiration)
            self.assertEqual(stock(), ((index, 0), (2 - index, 0), (11, 0)))
            self.assertEqual(case.line_ids.remaining_qty, 2 - index)
            if index == 1:
                with self.assertRaises(ValidationError):
                    outdated.action_confirm()
                with self.assertRaises(ValidationError):
                    self._step(case, self.warehouse_user, "start", plan_id=plan.id, evidence=True)
                with self.assertRaises(ValidationError):
                    self._step(case, self.manager, "close")
        forecast = self.nvt._gs25_qualified_forecast(self.tracked)[self.tracked.id]
        self.assertEqual((forecast["eligible"], forecast["incoming"], forecast["forecast"]), (11, 0, 11))
        self.assertEqual(len(dispatch.move_ids.returned_move_ids), 2)
        self._step(case, self.manager, "close")
        self.assertEqual(case.state, "closed")

    def test_w10_rc01b_transit_reservation_blocks_correction_atomically(self):
        dispatch, case, plans, lot = self._overstated_dispatch([2])
        self._enable_dw_stock_role()
        plan = plans[0]
        move = self.env["stock.move"].create({
            "company_id": self.company.id, "product_id": self.tracked.id, "product_uom": self.tracked.uom_id.id,
            "product_uom_qty": 1, "location_id": self.transit.id, "location_dest_id": self.dw.lot_stock_id.id,
            "picking_type_id": self.dw.int_type_id.id,
        })
        move._action_confirm()
        move._action_assign()
        self.assertEqual(self._quant(self.transit, self.tracked, lot), (2, 1))
        version = case.resolution_version
        with self.assertRaisesRegex(ValidationError, "Tồn khả dụng"):
            self._step(case, self.warehouse_user, "start", plan_id=plan.id, evidence=True)
        self.assertEqual((case.resolution_version, plan.state, plan.executed_qty), (version, "agreed", 0))
        self.assertFalse(plan.execution_picking_id | dispatch.move_ids.returned_move_ids.picking_id)
        self.assertEqual(self._quant(self.transit, self.tracked, lot), (2, 1))

    def test_w10_rc01_verified_count_error_keeps_versions_and_closes_after_intake(self):
        _, receipt, _ = self._prepared(13, 11, 11, 0)
        old_count = receipt._gs25_current_count()
        case = self._forward(receipt, "sl")
        original_name = case.name
        self._step(case, self.warehouse_user, "accept_dw")
        plan = self._propose(case, "reconcile", 2, "count_error")
        self._step(case, self.warehouse_user, "respond", evidence=True)
        self._step(case, self.manager, "agree")
        self.assertFalse(plan.with_user(self.employee).can_verified_recount)
        self.assertTrue(plan.with_user(self.manager).can_verified_recount)
        with self.assertRaises(AccessError):
            self._step(case, self.employee, "recount_verified", plan_id=plan.id, evidence=True)
        with self.assertRaises(ValidationError):
            self._step(case, self.manager, "recount_verified", plan_id=plan.id)
        wizard = self._quoted(case, self.manager, "recount_verified", plan_id=plan.id, evidence=True)
        outdated = self._quoted(case, self.manager, "recount_verified", plan_id=plan.id, evidence=True)
        wizard.action_confirm()
        with self.assertRaises(ValidationError):
            outdated.action_confirm()
        with self.assertRaises(AccessError):
            wizard.action_confirm()
        self.assertEqual((receipt.gs25_count_revision, old_count.counted_qty), (2, 11))
        self.assertEqual(self._quant(self.transit)[0], 13)
        self.assertEqual(plan.state, "superseded")
        self._count(receipt, 13)
        receipt.action_gs25_confirm_count()
        self.assertEqual((case.name, case.verified_recount_revision), (original_name, 2))
        self.assertFalse(case._gs25_current_lines())
        self.assertFalse(case.ready_to_close)
        self.assertTrue(case.resolution_event_ids.filtered(lambda event: event.operation == "recount_verified").evidence_ids)
        receipt.action_gs25_prepare_quality()
        receipt._gs25_current_quality().write(self._qc_values(13))
        receipt.action_gs25_confirm_quality()
        receipt.action_gs25_finalize_receipt()
        receipt.action_gs25_store_accepted()
        self._step(case, self.manager, "close")
        self.assertEqual(case.state, "closed")
        self.assertEqual((self._quant(self.transit), self._quant(self.nvt.lot_stock_id)), ((0, 0), (13, 0)))

    def test_w10_rc01_receive_good_while_rejected_verify_and_short_stay_open(self):
        quarantine = self._layout()
        good, rejected, verify = self.lots
        _, receipt, _ = self._chain([(6, good), (5, rejected), (4, verify)], product=self.tracked)
        receipt = self._start(receipt)
        for line in receipt._gs25_current_count():
            line.write({"is_counted": True, "counted_qty": 5 if line.source_lot_id == good else line.shipped_qty})
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        for line in receipt._gs25_current_quality():
            if line.lot_id == good:
                line.write(self._qc_values(5, 0, "match"))
            elif line.lot_id == rejected:
                line.write(self._qc_values(0, 5, "match"))
            else:
                line.write(dict(self._qc_values(0, 4, "missing"), note="Cần kiểm tra lại mã lô"))
        receipt.action_gs25_confirm_quality()
        kd = self._exceptions(receipt, "kd")
        for line in kd.line_ids:
            line._gs25_isolate(line.quantity, "Đã tách hàng vật lý", False, 0)
        self.assertEqual(sum(kd.line_ids.mapped("failed_qty")), 5)
        self.assertEqual(sum(kd.line_ids.mapped("verification_qty")), 4)
        receipt.action_gs25_finalize_receipt()
        receipt.action_gs25_store_accepted()
        self.assertEqual(self._quant(self.nvt.lot_stock_id, self.tracked, good), (5, 0))
        self.assertEqual(self._quant(quarantine.rejected_id, self.tracked, rejected), (5, 0))
        self.assertEqual(self._quant(quarantine.verification_id, self.tracked, verify), (0, 0))
        self.assertEqual(self._quant(self.transit, self.tracked, verify), (4, 0))
        self.assertEqual(self._quant(self.transit, self.tracked, good), (1, 0))
        self.assertEqual(self._exceptions(receipt, "sl").line_ids.remaining_qty, 1)
        self.assertEqual(kd.state, "draft")
        self.assertEqual(self.nvt._gs25_qualified_forecast(self.tracked)[self.tracked.id]["forecast"], 5)

    def test_w10_rc01_recount_multiple_lines_preserves_remaining_discrepancy(self):
        _, receipt, _ = self._chain([(6, self.lots[0]), (7, self.lots[1])], product=self.tracked)
        receipt = self._start(receipt)
        for line in receipt._gs25_current_count():
            line.write({"is_counted": True, "counted_qty": line.shipped_qty - 1})
        receipt.action_gs25_confirm_count()
        case = self._forward(receipt, "sl")
        old_lines = case.line_ids
        self._step(case, self.warehouse_user, "accept_dw")
        for line in old_lines:
            self._step(case, self.warehouse_user, "plan", proposed_method="reconcile",
                       line_id=line.id, quantity=line.quantity, verification="count_error")
        self._step(case, self.warehouse_user, "respond", evidence=True)
        self._step(case, self.manager, "agree")
        self._step(case, self.manager, "recount_verified", plan_id=old_lines[0].plan_ids.id, evidence=True)
        for line in receipt._gs25_current_count():
            quantity = line.shipped_qty - int(line.source_lot_id == self.lots[0])
            line.write({"is_counted": True, "counted_qty": quantity})
        receipt.action_gs25_confirm_count()
        self.assertEqual((case.state, case.count_revision, case._gs25_current_lines().quantity), ("supplement", 2, 1))
        self.assertEqual(set(old_lines.plan_ids.mapped("state")), {"superseded"})
        self.assertFalse(case.ready_to_close)
        self.assertTrue(case.resolution_event_ids.filtered(lambda event: event.operation == "recount_verified"))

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
        detail = first.with_user(self.employee).action_open_resolution_detail()
        self.assertEqual((detail["res_model"], detail["res_id"]), (first._name, first.id))
        with self.assertRaises(ValidationError):
            first.with_user(self.manager).write({"quantity": 1})
        another_employee = self.env["res.users"].create({
            "name": "Nhân viên khác", "login": "fixture_rc01_other_employee",
            "company_id": self.company.id, "company_ids": [Command.set(self.company.ids)],
            "group_ids": [Command.set([self.env.ref("gs25_receiving.group_receiving_user").id])],
        })
        with self.assertRaises(AccessError):
            self._step(case, another_employee, "start", plan_id=first.id)
        self._step(case, self.employee, "start", plan_id=first.id, note=False)
        self.assertEqual((first.executed_qty, first.sudo().execution_picking_id.state), (0, "draft"))
        with self.assertRaises(ValidationError):
            first.sudo().execution_picking_id.button_validate()
        with self.assertRaises(ValidationError):
            self._step(case, self.employee, "start", plan_id=first.id)
        with self.assertRaises(AccessError):
            self._step(case, self.employee, "finish", plan_id=first.id, note=False)
        self._step(case, self.manager, "finish", plan_id=first.id, note=False)
        self.assertEqual((first.executed_qty, case.line_ids.remaining_qty), (2, 3))
        self.assertEqual(self._quant(config.rejected_id, self.tracked, lot), (3, 0))
        self.assertEqual(self._quant(target, self.tracked, lot), (2, 0))
        with self.assertRaises(ValidationError):
            self._step(case, self.manager, "close")
        self._step(case, self.employee, "start", plan_id=second.id)
        self._step(case, self.manager, "finish", plan_id=second.id)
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
        self._step(case, self.employee, "reinspect", plan_id=plan.id, inspection_result="pass",
                   ownership_verified=True, evidence=True)
        self.assertEqual(case.resolution_event_ids.filtered(lambda event: event.operation == "reinspect")[0].actor_id,
                         self.employee)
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
        wizard = self._quoted(case, self.manager, "finish", plan_id=plan.id)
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
        reconcile = self._propose(case, "reconcile", 5, "in_transit")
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
        self.assertEqual(self.nvt._gs25_qualified_forecast(self.product)[self.product.id]["incoming"], 0)
        self._step(case, self.warehouse_user, "start", plan_id=plan.id, evidence=True)
        stock_product.invalidate_recordset(["virtual_available"])
        self.assertEqual(stock_product.virtual_available, 30)
        expected = self.nvt._gs25_qualified_forecast(self.product)[self.product.id]
        self.assertEqual((expected["eligible"], expected["incoming"], expected["forecast"]), (25, 5, 30))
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
        self.assertEqual((reconcile.state, case.line_ids.replenished_qty, case.line_ids.remaining_qty), ("agreed", 5, 5))
        actual_stock = self.nvt._gs25_qualified_forecast(self.product)[self.product.id]
        self.assertEqual((actual_stock["eligible"], actual_stock["incoming"], actual_stock["forecast"]), (30, 0, 30))
        self.assertEqual(self._quant(self.nvt.lot_stock_id), (30, 0))
        self.assertEqual(self._quant(self.transit)[0], 5)
        with self.assertRaisesRegex(ValidationError, "nghĩa vụ"):
            self._step(case, self.manager, "close")
        print("RC4_EVIDENCE makeup", "transit 5->5", "NVT/Stock 25->30",
              plan.sudo().execution_picking_id.name, incoming.name)
