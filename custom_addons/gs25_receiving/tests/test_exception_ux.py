from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged

from .test_receiving_stock import ReceivingStockFixture


@tagged("post_install", "-at_install")
class TestExceptionUX(ReceivingStockFixture, TransactionCase):
    def _shortage(self):
        lot = self.lots[0]
        self.tracked.write({"name": "GO trà sữa 330ml x chai", "default_code": "GS25-0032"})
        lot.name = "GS25-0032-DW01"
        _, receipt, _ = self._prepared(13, 11, 11, 0, self.tracked, lot, "match")
        receipt.action_gs25_finalize_receipt()
        receipt.action_gs25_store_accepted()
        case = self._exceptions(receipt, "sl")
        self.assertEqual(self._quant(self.transit, self.tracked, lot), (2, 0))
        return case

    def _open(self, case, actor, method, **values):
        action = getattr(case.with_user(actor), method)()
        return self.env[action["res_model"]].with_user(actor).with_context(**action["context"]).create(values)

    def _send_manager(self, case):
        case._gs25_current_lines().write({"reason": "DW xuất 13, NVT đếm 11."})
        self._attach_count_video(case.picking_id)
        case.action_submit()
        return case.with_user(self.manager)

    def _begin_response(self, case):
        manager_case = self._send_manager(case)
        manager_case.action_confirm()
        manager_case.action_forward()
        self._open(case, self.warehouse_user, "action_rc4_accept", note="DW tiếp nhận").action_confirm()

    def _response_values(self, line, qty):
        return {"line_id": line.id, "proposed_method": "reconcile", "quantity": qty,
                "verification": "in_transit", "note": "Đối chiếu biên bản xuất và số lượng nhận."}

    def test_ux15_to_18_owner_supplement_and_plan_visibility(self):
        case = self._shortage()
        line = case._gs25_current_lines()
        managed = case.with_user(self.manager)
        self.assertEqual((line.shipped_qty, line.counted_qty, line.quantity), (13, 11, 2))
        self.assertIn("GO trà sữa", line.with_user(self.employee).display_name)
        self.assertTrue(case.missing_submission_reason)
        self.assertTrue(case.can_submit)
        self.assertFalse(managed.can_submit)
        self.assertFalse(line.can_view_plans)
        with self.assertRaises(ValidationError):
            line.action_plans()
        self._send_manager(case)
        self.assertFalse(line.can_view_plans)
        old_name, revision = case.name, case.revision
        self._open(case, self.manager, "action_supplement", reason="Cần kèm biên bản bàn giao").action_confirm()
        self.assertEqual(case.supplement_request, "Cần kèm biên bản bàn giao")
        managed._gs25_update({"supplement_reason": False})
        self.assertEqual(case.supplement_request, "Cần kèm biên bản bàn giao")
        self.assertFalse(line.can_view_plans)
        with self.assertRaises(AccessError):
            managed.action_submit()
        self.assertEqual(line.action_edit_explanation()["target"], "current")
        with self.assertRaises(AccessError):
            line.write({"quantity": 3})
        attachment = self.env["ir.attachment"].with_user(self.employee).create({
            "name": "Biên bản UX02.txt", "res_model": line._name, "res_id": line.id, "raw": b"13 - 11 = 2",
        })
        line.write({"note": "Đã đối chiếu cùng người giao.", "evidence_ids": [Command.link(attachment.id)]})
        case.action_submit()
        managed.action_confirm()
        self.assertEqual((case.name, case.revision, len(case.submission_history)), (old_name, revision, 2))
        self.assertEqual(line.quantity, 2)
        self.assertTrue(line.can_view_plans)
        self.assertTrue(line.action_plans()["views"][1][0])
        with self.assertRaises(ValidationError):
            line.action_edit_explanation()

    def test_ux15_kd_uses_existing_qc_reason(self):
        _, receipt, _ = self._prepared(5, 5, 0, 5)
        case = self._exceptions(receipt, "kd")
        line = case._gs25_current_lines()
        self.assertFalse(case.missing_submission_reason)
        self.assertFalse(line.reason)
        self.assertTrue(line.quality_reason_ids)
        self.assertEqual(line.action_edit_explanation()["res_id"], line.id)
        case.action_submit()
        self.assertEqual(case.state, "submitted")

    def test_ux19_response_is_atomic_versioned_and_changes_no_stock(self):
        case = self._shortage()
        self._begin_response(case)
        line = case._gs25_current_lines()
        actor = self.warehouse_user
        stale = self._open(case, actor, "action_rc4_respond", note="Bản phản hồi cũ")
        with self.assertRaises(AccessError):
            case.with_user(self.employee).action_rc4_respond()
        version = case.resolution_version
        pending = self._open(case, actor, "action_rc4_respond", note="Phản hồi chưa hợp lệ")
        self.assertEqual(pending.response_line_ids.line_id, line)
        with self.assertRaisesRegex(ValidationError, "nhập nội dung"):
            self._open(case, actor, "action_rc4_respond").action_confirm()
        other_dw = self.env["res.users"].create({
            "name": "DW UX02 khác", "login": "ux02_another_dw", "company_id": self.company.id,
            "company_ids": [Command.set(self.company.ids)],
            "group_ids": [Command.set(self.env.ref("gs25_receiving.group_receiving_warehouse").ids)],
        })
        with self.assertRaises(AccessError):
            pending.response_line_ids.with_user(other_dw).write({"quantity": 1})
        pending.response_line_ids.write(self._response_values(line, 1))
        pending.response_line_ids = [Command.create(self._response_values(line, 2))]
        with self.assertRaisesRegex(ValidationError, "vượt"):
            pending.action_confirm()
        self.assertFalse(line.plan_ids)
        self.assertEqual((case.state, case.resolution_version), ("verifying", version))
        before = self.env["stock.picking"].search_count([("company_id", "=", self.company.id)])
        good = self._open(case, actor, "action_rc4_respond", note="DW xác nhận thiếu 2 khi nhận")
        good.response_line_ids.write(self._response_values(line, 2))
        good.action_confirm()
        self.assertEqual(case.state, "answered")
        self.assertEqual((line.plan_ids.quantity, line.plan_ids.state), (2, "proposed"))
        self.assertEqual(len(case.resolution_event_ids.filtered(lambda event: event.operation == "respond")), 1)
        self.assertEqual(self.env["stock.picking"].search_count([("company_id", "=", self.company.id)]), before)
        self.assertEqual(self._quant(self.transit, self.tracked, self.lots[0]), (2, 0))
        with self.assertRaises(ValidationError):
            stale.action_confirm()
        with self.assertRaises(ValidationError):
            self._open(case, self.manager, "action_rc4_close", note="Chưa thống nhất")
        self._open(case, self.manager, "action_rc4_agree", note="Thống nhất đối soát").action_confirm()
        self.assertEqual(line.plan_ids.state, "agreed")

    def test_ux20_notifications_follow_roles_and_use_inbox_preference(self):
        (self.employee | self.manager | self.warehouse_user).write({"notification_type": "inbox"})
        outside = self.env["res.company"].create({"name": "UX02 ngoài phạm vi"})
        outsider = self.env["res.users"].create({
            "name": "UX02 ngoài phạm vi", "login": "ux02_outside", "company_id": outside.id,
            "company_ids": [Command.set(outside.ids)],
            "group_ids": [Command.set(self.env.ref("gs25_receiving.group_receiving_warehouse").ids)],
            "notification_type": "inbox",
        })
        case = self._shortage()
        managed = self._send_manager(case)
        self._open(case, self.manager, "action_supplement", reason="Bổ sung biên bản còn thiếu").action_confirm()
        case.action_submit()
        managed.action_confirm()
        managed.action_forward()
        dw = self.warehouse_user
        self._open(case, dw, "action_rc4_accept", note="Đã nhận hồ sơ").action_confirm()
        self._open(case, dw, "action_rc4_request", note="Cần ảnh niêm phong").action_confirm()
        self.assertFalse(case.line_ids.can_view_plans)
        self._open(case, self.employee, "action_rc4_supply", note="Đã bổ sung ảnh").action_confirm()
        self.assertTrue(case.line_ids.can_view_plans)
        reply = self._open(case, dw, "action_rc4_respond", note="DW xác nhận thiếu khi nhận")
        reply.response_line_ids.write(self._response_values(case.line_ids, 2))
        reply.action_confirm()
        self._open(case, self.manager, "action_rc4_agree", note="Thống nhất đối soát").action_confirm()
        with self.assertRaises(ValidationError):
            reply.action_confirm()
        messages = self.env["mail.message"].search([
            ("model", "=", case._name), ("res_id", "=", case.id), ("message_type", "=", "user_notification"),
        ], order="id")
        expected = [self.manager, self.employee, self.manager, dw, self.employee, dw, self.manager, dw]
        self.assertEqual([msg.partner_ids for msg in messages], [user.partner_id for user in expected])
        self.assertNotIn(outsider.partner_id, messages.partner_ids)
        self.assertEqual(messages.author_id, self.env.ref("base.partner_root"))
        self.assertTrue(all(case.name in msg.body and "/odoo/action-" in msg.body for msg in messages))
        self.assertIn("Bổ sung biên bản còn thiếu", messages[1].body)
        self.assertIn("DW xác nhận thiếu khi nhận", messages[6].body)
        inbox = self.env["mail.notification"].search([("mail_message_id", "in", messages.ids)])
        self.assertEqual(len(inbox), len(messages))
        self.assertEqual(set(inbox.mapped("notification_type")), {"inbox"})

    def test_ux21_case_plan_actions_follow_state_scope_and_roles(self):
        sl = self._shortage()
        _, receipt, _ = self._prepared(5, 5, 0, 5)
        kd = self._exceptions(receipt, "kd")
        for case in sl | kd:
            for state in ("draft", "submitted", "supplement", "confirmed", "sent_dw", "verifying", "awaiting_info",
                          "answered", "handling", "closed", "cancelled"):
                case._gs25_update({"state": state, "forwarded_at": case.create_date if state not in (
                    "draft", "submitted", "supplement", "confirmed", "cancelled",
                ) else False})
                for actor in self.employee | self.manager | self.warehouse_user:
                    with self.subTest(kind=case.kind, state=state, actor=actor.name):
                        current = case.with_user(actor)
                        if state in ("answered", "handling", "closed"):
                            self.assertTrue(current.can_open_resolution_plans)
                            action = current.action_resolution_plans()
                            self.assertEqual(action["domain"], [("line_id.exception_id", "=", case.id)])
                            self.assertEqual(action["views"][1][0], self.env.ref(
                                "gs25_receiving.view_exception_plan_readonly").id)
                        elif actor == self.warehouse_user and not case.forwarded_at:
                            with self.assertRaises(AccessError):
                                current.action_resolution_plans()
                        else:
                            self.assertFalse(current.can_open_resolution_plans)
                            with self.assertRaises(ValidationError):
                                current.action_resolution_plans()

    def test_ux21_22_case_navigation_reads_only_current_case_and_labels_history(self):
        case = self._shortage()
        self._begin_response(case)
        line = case._gs25_current_lines()
        reply = self._open(case, self.warehouse_user, "action_rc4_respond", note="Đối chiếu biên bản giao nhận")
        reply.response_line_ids.write(self._response_values(line, 2))
        reply.action_confirm()
        self._open(case, self.manager, "action_rc4_agree", note="Thống nhất đối soát thiếu hai chai").action_confirm()
        _, other_receipt, _ = self._prepared(5, 5, 0, 5)
        other = self._exceptions(other_receipt, "kd")
        model = self.env["gs25.receiving.exception.plan"]
        model._gs25_create_resolution({"line_id": other.line_ids.id, "method": "recheck", "quantity": 1})
        before = (case.resolution_version, case.state, len(case.resolution_event_ids))
        for actor in self.employee | self.manager | self.warehouse_user:
            action = case.with_user(actor).action_resolution_plans()
            plan = model.with_user(actor).search(action["domain"])
            self.assertEqual(plan.ids, line.plan_ids.ids)
            self.assertEqual(plan.display_name, "Đối soát sai lệch")
            self.assertEqual(plan.form_title, "Đối soát sai lệch · GS25-0032")
            self.assertEqual(plan.case_id.id, case.id)
            self.assertEqual(plan.lot_id.id, line.lot_id.id)
            self.assertEqual((plan.quantity, plan.executed_qty, plan.remaining_plan_qty), (2, 0, 2))
            self.assertIn("phần thiếu đang ở trung chuyển", plan.execution_guidance)
            self.assertIn("Chưa có quy trình ghi nhận hoàn tất đối soát", plan.execution_guidance)
            with self.assertRaises(AccessError):
                plan.action_rc4_start()
            event = case.with_user(actor).resolution_event_ids.filtered("plan_id")
            self.assertTrue(event)
            self.assertEqual(event.plan_id.display_name, plan.display_name)
            self.assertFalse(case.with_user(actor).can_act_on_resolution_plans)
            with self.assertRaises(ValidationError if actor == self.manager else AccessError):
                self._open(case, actor, "action_rc4_close", note="Nghĩa vụ chưa hoàn tất").action_confirm()
        self.assertEqual((case.resolution_version, case.state, len(case.resolution_event_ids)), before)
        case._gs25_update({"state": "closed"})
        with patch.object(type(case), "_gs25_source_current", return_value=False):
            current = case.with_user(self.manager)
            self.assertTrue(current.can_open_resolution_plans)
            self.assertFalse(current.can_act_on_resolution_plans)
            self.assertEqual(model.search(current.action_resolution_plans()["domain"]), line.plan_ids)

    def test_ux21_primary_button_uses_existing_execution_role(self):
        self.env["gs25.receiving.resolution.policy"].create({"company_id": self.company.id, "allow_makeup": True})
        case = self._shortage()
        self._begin_response(case)
        line = case._gs25_current_lines()
        response = self._open(case, self.warehouse_user, "action_rc4_respond", note="Đề nghị giao bù hai chai")
        response.response_line_ids.write(dict(self._response_values(line, 2), proposed_method="makeup"))
        response.action_confirm()
        for actor in self.employee | self.manager | self.warehouse_user:
            self.assertFalse(case.with_user(actor).can_act_on_resolution_plans)
        self._open(case, self.manager, "action_rc4_agree", note="Thống nhất giao bù").action_confirm()
        self.assertTrue(case.with_user(self.warehouse_user).can_act_on_resolution_plans)
        plan = line.plan_ids
        for actor in self.employee | self.manager:
            self.assertFalse(case.with_user(actor).can_act_on_resolution_plans)
            with self.assertRaises(AccessError):
                plan.with_user(actor).action_rc4_start()
        self.assertEqual(plan.with_user(self.warehouse_user).action_rc4_start()["context"]["default_plan_id"], plan.id)
        self.assertEqual(plan.state, "agreed")
        self.assertFalse(plan.execution_picking_id)

    def test_ux25_reconciliation_cannot_be_completed_by_start_wizard(self):
        case = self._shortage()
        self._begin_response(case)
        response = self._open(case, self.warehouse_user, "action_rc4_respond", note="Còn hai chai ở trung chuyển")
        response.response_line_ids.write(self._response_values(case.line_ids, 2))
        response.action_confirm()
        self._open(case, self.manager, "action_rc4_agree", note="Thống nhất đối soát").action_confirm()
        plan = case.line_ids.plan_ids
        version = case.resolution_version
        wizard = self.env["gs25.receiving.resolution.wizard"].with_user(self.manager).create({
            "case_id": case.id, "plan_id": plan.id, "operation": "start", "version": version,
            "note": "Không được tự ghi nhận hoàn tất đối soát",
        })
        with self.assertRaisesRegex(ValidationError, "chờ căn cứ đối soát"):
            wizard.action_confirm()
        self.assertEqual((case.state, case.resolution_version, plan.state), ("handling", version, "agreed"))
        self.assertEqual((plan.executed_qty, plan.remaining_plan_qty), (0, 2))
        self.assertFalse(plan.execution_picking_id)
        self.assertEqual(self._quant(self.transit, self.tracked, self.lots[0]), (2, 0))
