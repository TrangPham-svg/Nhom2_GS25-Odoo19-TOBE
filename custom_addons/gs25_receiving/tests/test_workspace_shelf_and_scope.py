from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged

from .test_receiving_shelf import ShelfFixture


@tagged("post_install", "-at_install", "gs25_workspace")
class TestWorkspaceShelfAndScope(ShelfFixture, TransactionCase):

    def test_receipt_shelf_drawer_and_stock_guard(self):
        layout = self._shelf_layout()
        rule = self._shelf_rule(layout, minimum=3, target=5, product=self.tracked)
        lot = self.lots[0]
        _dispatch, receipt, _move = self._chain([(5, lot)], product=self.tracked)
        receipt = self._start(receipt)
        self._count(receipt, 5)
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        receipt._gs25_current_quality().write(dict(self._qc_values(5, lot_check="match"), observed_lot=lot.name))
        receipt.action_gs25_confirm_quality()
        receipt.action_gs25_finalize_receipt()
        receipt.action_gs25_store_accepted()
        api = self.env["stock.picking"].with_user(self.employee)
        result = api.gs25_workspace_table("receipt", receipt.id, "shelf")
        self.assertEqual([row["id"] for row in result["rows"]], rule.ids)
        preview = api.gs25_workspace_operate("receipt", receipt.id, "preview_shelf", {"id": rule.id})["wizard"]
        wizard = self.env[preview["res_model"]].with_user(self.employee).browse(preview["res_id"])
        self.assertEqual(wizard.transfer_qty, 5)
        new = wizard.action_confirm()
        picking = self.env["stock.picking"].browse(new["res_id"])
        self.assertEqual(picking.gs25_shelf_source_receipt_id, receipt)
        api.gs25_workspace_operate("transfer", picking.id, "confirm_shelf")
        self.assertEqual((picking.state, picking.move_line_ids.lot_id, picking.move_line_ids.quantity),
                         ("done", lot, 5))
        with self.assertRaises(AccessError):
            api.gs25_workspace_operate("receipt", receipt.id, "preview_shelf", {"id": rule.id})

    def test_cross_company_context_and_records_denied(self):
        _dispatch, receipt, _move = self._chain([(1, None)])
        foreign = self.env["res.company"].create({"name": "GS25 workspace foreign test"})
        role = self.env.ref("gs25_receiving.group_receiving_user")
        user = self.env["res.users"].create({
            "name": "Foreign NVT", "login": "workspace_foreign",
            "company_id": foreign.id, "company_ids": [Command.set(foreign.ids)],
            "group_ids": [Command.set(role.ids)],
        })
        api = self.env["stock.picking"].with_user(user).with_context(allowed_company_ids=foreign.ids)
        with self.assertRaises(AccessError):
            api.gs25_workspace_detail("receipt", receipt.id)
        with self.assertRaises(AccessError):
            api.gs25_workspace_operate("receipt", receipt.id, "start_receipt")
        with self.assertRaises(AccessError):
            api.with_context(allowed_company_ids=self.company.ids).gs25_workspace_detail("receipt", receipt.id)

    def test_legacy_lot_order_uses_arrival_when_removal_date_is_absent(self):
        earlier_arrival, earlier_expiry = self.lots[:2]
        now = fields.Datetime.now()
        earlier_arrival.write({"expiration_date": now + timedelta(days=30), "removal_date": False})
        earlier_expiry.write({"expiration_date": now + timedelta(days=20), "removal_date": False})
        self.assertFalse((earlier_arrival | earlier_expiry).mapped("removal_date")[0])
        self._put(self.dw.lot_stock_id, 2, self.tracked, earlier_arrival)
        self._put(self.dw.lot_stock_id, 2, self.tracked, earlier_expiry)
        quants = self.env["stock.quant"].search([
            ("location_id", "=", self.dw.lot_stock_id.id),
            ("lot_id", "in", (earlier_arrival | earlier_expiry).ids),
        ])
        for quant in quants:
            quant.in_date = now - timedelta(days=2 if quant.lot_id == earlier_arrival else 1)
        stock = self.dw._gs25_qualified_stock(self.tracked, supply=True)
        rows = self.dw._gs25_qualified_allocations(self.tracked, stock)[self.tracked.id]
        self.assertEqual([quant.lot_id for quant, _quantity in rows], [earlier_arrival, earlier_expiry])

    def test_date_check_partial_hold_changes_eligible_stock_only(self):
        staff = self.employee
        staff.group_ids = [Command.link(self.env.ref("gs25_date_check.group_gs25_date_check_user").id)]
        lot = self.lots[0]
        self._put(self.nvt.lot_stock_id, 10, self.tracked, lot)
        self._layout()
        before = self.nvt._gs25_qualified_stock(self.tracked)[self.tracked.id]
        self.assertEqual((before["physical"], before["eligible"], before["available"]), (10, 10, 10))
        case = self.env["gs25.date.check.record"].with_user(staff).create({"lot_id": lot.id})
        case.action_gs25_take_snapshot()
        for line in case.current_inspection_line_ids:
            line.write({"counted_qty": 10 if line.location_id == self.nvt.lot_stock_id else 0, "counted": True})
            if line.location_id == self.nvt.lot_stock_id:
                line.hold_input_qty = 3
        case._gs25_report_quarantine("verify", "Workspace fixture 3 of 10", case.inspection_revision)
        after = self.nvt._gs25_qualified_stock(self.tracked)[self.tracked.id]
        self.assertEqual((after["physical"], after["eligible"], after["available"]), (10, 7, 7))
        self.assertFalse(case.quarantine_posted_qty)

    def test_receiving_day_threshold_differs_by_timezone_at_midnight(self):
        now = fields.Datetime.to_datetime("2026-12-16 16:58:00")
        lot = self.lots[0]
        lot.expiration_date = fields.Datetime.to_datetime("2026-12-16 17:02:00")
        self.assertFalse(
            self.dw.with_context(tz="Asia/Ho_Chi_Minh")._gs25_stock_lot_reason(self.tracked, lot, now, minimum=1)
        )
        self.assertTrue(self.dw.with_context(tz="UTC")._gs25_stock_lot_reason(self.tracked, lot, now, minimum=1))
