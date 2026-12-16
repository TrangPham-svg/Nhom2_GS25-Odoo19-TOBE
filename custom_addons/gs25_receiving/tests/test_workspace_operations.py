from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged

from .test_receiving import ReceivingFixture


@tagged("post_install", "-at_install", "gs25_workspace")
class TestWorkspaceOperations(ReceivingFixture, TransactionCase):

    def test_quality_action_requires_complete_draft_and_respects_receipt_role(self):
        _dispatch, receipt, _move = self._chain([(4, None)])
        receipt = self._start(receipt)
        self._count(receipt, 4)
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        api = self.env["stock.picking"].with_user(self.employee)
        receipt = receipt.with_user(self.employee)
        line = receipt._gs25_current_quality()

        def keys():
            return [command["key"] for command in api._gs25_workspace_operation_info("receipt", receipt)]

        self.assertEqual(keys()[0], "open_pending_quality")
        self.assertNotIn("confirm_quality", keys())
        line.write({"accepted_qty": 4})
        self.assertEqual(api.gs25_workspace_pending_line(receipt.id, "quality")["id"], line.id)
        self.assertNotIn("confirm_quality", keys())
        with self.assertRaises(ValidationError):
            receipt.action_gs25_confirm_quality()
        self.assertFalse(line.checked_at)

        line.write(self._qc_values(4, 0))
        receipt.invalidate_recordset(["gs25_gw_quality_complete"])
        self.assertEqual(keys()[0], "confirm_quality")
        self.assertFalse(api.gs25_workspace_pending_line(receipt.id, "quality"))
        self.assertFalse(line.checked_at)
        with self.assertRaises(AccessError):
            api.with_user(self.warehouse_user).gs25_workspace_pending_line(receipt.id, "quality")
        api.gs25_workspace_operate("receipt", receipt.id, "confirm_quality")
        self.assertTrue(line.checked_at)

    def test_dispatch_stale_quantity_and_mixed_role(self):
        dispatch, receipt, _move = self._chain([(10, None)], dispatch_now=False)
        self.warehouse_user.group_ids = [
            Command.link(self.env.ref("gs25_replenishment.group_gs25_replenishment_central").id),
            Command.link(self.env.ref("gs25_receiving.group_receiving_user").id),
        ]
        workspace = self.env["stock.picking"].with_user(self.warehouse_user)
        with self.assertRaises(AccessError):
            workspace.gs25_workspace_detail("receipt", receipt.id)
        with self.assertRaises(AccessError):
            workspace.gs25_workspace_operate("dispatch", dispatch.id, "validate_dispatch")
        workspace.gs25_workspace_operate("dispatch", dispatch.id, "receive_dispatch")
        lines = workspace.gs25_workspace_table("dispatch", dispatch.id, "moves")["rows"]
        self.assertEqual(len(lines), 1)
        row = lines[0]
        with self.assertRaises(ValidationError):
            workspace.gs25_workspace_operate("dispatch", dispatch.id, "dispatch_quantity", {
                "id": row["id"], "revision": "stale", "quantity": 2,
            })
        self.assertEqual(dispatch.move_line_ids.quantity, 10)
        self.assertFalse(dispatch.gs25_dispatch_handed_at)

    def test_multiple_exceptions_use_current_rows_and_native_actions(self):
        _dispatch, receipt, _move = self._chain([(10, self.lots[0]), (10, self.lots[1])], product=self.tracked)
        receipt = self._start(receipt)
        api = self.env["stock.picking"].with_user(self.employee)
        for row in api.gs25_workspace_table("receipt", receipt.id, "count")["rows"]:
            line = self.env["gs25.receiving.count.line"].browse(row["id"])
            api.gs25_workspace_operate("receipt", receipt.id, "save_count", {
                "id": row["id"], "revision": row["editor"]["revision"],
                "counted_qty": 8 if line.source_lot_id == self.lots[0] else 10, "is_counted": True,
            })
        api.gs25_workspace_operate("receipt", receipt.id, "confirm_count")
        api.gs25_workspace_operate("receipt", receipt.id, "prepare_quality")
        quality_rows = api.gs25_workspace_table("receipt", receipt.id, "quality")["rows"]
        pending = api.gs25_workspace_pending_line(receipt.id, "quality")
        by_id = {row["id"]: row for row in quality_rows}
        self.assertEqual(len(by_id), 2)
        for _row in quality_rows:
            self.assertTrue(pending)
            row = by_id.pop(pending["id"])
            quality = self.env["gs25.receiving.quality.line"].browse(row["id"])
            fail = quality.lot_id == self.lots[1]
            api.gs25_workspace_operate("receipt", receipt.id, "save_quality", {
                "id": row["id"], "revision": row["editor"]["revision"],
                "accepted_qty": quality.counted_qty - int(fail),
                "failed_qty": int(fail), "verification_qty": 0, "lot_check": "match",
                "observed_lot": quality.lot_id.name, "packaging": "ok", "condition": "ok",
                "seal": "na", "storage": "na",
            })
            if fail:
                quality.with_user(self.employee).write({
                    "reason_ids": [Command.set(self.env.ref("gs25_receiving.quality_reason_condition").ids)],
                })
            pending = api.gs25_workspace_pending_line(receipt.id, "quality", row["id"])
        self.assertFalse(pending)
        api.gs25_workspace_operate("receipt", receipt.id, "confirm_quality")
        sl = receipt.gs25_exception_ids.filtered(lambda case: case.kind == "sl")
        kd = receipt.gs25_exception_ids.filtered(lambda case: case.kind == "kd")
        self.assertEqual((sl.line_ids.quantity, kd.line_ids.quantity), (2, 1))
        rows = api.gs25_workspace_table("case", kd.id, "case_lines")["rows"]
        self.assertEqual([row["id"] for row in rows], kd.line_ids.ids)
        with self.assertRaises(AccessError):
            api.gs25_workspace_operate("case", kd.id, "case_origin", {"id": sl.line_ids.id})
        source = api.gs25_workspace_operate("case", kd.id, "case_origin", {"id": kd.line_ids.id})
        self.assertEqual(source["wizard"]["res_id"], kd.line_ids.quality_line_id.id)
        self.assertFalse(kd.line_ids.posted_isolation_qty)
        self.assertNotEqual(receipt.state, "done")

    def test_forecast_by_covered_source_and_count_boundary(self):
        _dispatch, receipt, _move = self._chain([(10, None)])
        receipt = self._start(receipt)
        product = self.product
        self.assertEqual(self.nvt._gs25_qualified_forecast(product)[product.id]["incoming"], 10)
        self._count(receipt, 5)
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        receipt._gs25_current_quality().write(self._qc_values(4, 1))
        receipt.action_gs25_confirm_quality()
        self.assertEqual(self.nvt._gs25_qualified_forecast(product)[product.id]["incoming"], 4)

    def test_merged_dispatch_origins_count_once_in_receiving_and_forecast(self):
        proposal = self._proposal(self.product, 10)
        first, combined, combined_move = self._chain([(4, None)], proposal=proposal, demand=10, dispatch_now=False)
        second, redundant, redundant_move = self._chain([(6, None)], proposal=proposal, dispatch_now=False)
        combined_move.write({"move_orig_ids": [Command.link(second.move_ids.id)]})
        redundant_move.write({"move_orig_ids": [Command.clear()]})
        redundant.action_cancel()
        self._handover_dispatch(first)
        self._handover_dispatch(second)
        self.assertEqual(combined._gs25_receiving_sources(), first | second)
        self.assertEqual(self.nvt._gs25_qualified_forecast(self.product)[self.product.id]["incoming"], 10)
        combined = self._start(combined)
        lines = combined._gs25_current_count()
        self.assertEqual(len(lines), 2)
        self.assertEqual(set(lines.mapped("shipped_qty")), {4, 6})
        self.assertEqual(len(lines.source_move_line_id), 2)
        self.assertEqual(sum(lines.mapped("shipped_qty")), 10)
