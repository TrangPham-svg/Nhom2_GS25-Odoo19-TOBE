from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged

from .test_receiving_shelf import ShelfFixture


@tagged("post_install", "-at_install")
class TestReceivingUX(ShelfFixture, TransactionCase):
    def test_ux03_04_05_06_qc_handover_and_lot(self):
        dispatch, receipt, _move = self._chain([(4, self.lots[0])], product=self.tracked)
        action = receipt.with_user(self.employee).action_gs25_start_receiving()
        self.assertIn(dispatch.name, action["context"]["default_handover"])
        wizard = self.env[action["res_model"]].with_user(self.employee).with_context(**action["context"]).create({})
        wizard.action_confirm()
        receipt = receipt.with_user(self.employee)
        self.assertFalse(receipt.gs25_receiving_note)
        self._count(receipt, 4)
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        line = receipt._gs25_current_quality()
        for record in (line, line.count_line_id):
            self.assertIn(self.tracked.name, record.display_name)
            self.assertIn(receipt.name, record.display_name)
        self.assertEqual(line.result_display, "pending")
        self.assertFalse(line.packaging)
        line.action_gs25_use_expected_lot()
        self.assertEqual(line.observed_lot, self.lots[0].name)
        self.assertEqual(line.lot_check, "pending")
        line.observed_lot = "Mã lô nhân viên đã xác minh"
        line.action_gs25_use_expected_lot()
        self.assertEqual(line.observed_lot, "Mã lô nhân viên đã xác minh")

    def _assert_intake_preview(self, accepted, rejected, kind):
        if rejected:
            self._layout()
        _, receipt, _move = self._prepared(5, 5, accepted, rejected)
        if rejected:
            self._isolate(receipt, rejected)
        self.assertEqual(receipt.gs25_intake_kind, kind)
        action = receipt.action_gs25_open_intake()
        wizard = self.env[action["res_model"]].with_user(self.employee).browse(action["res_id"])
        self.assertEqual(wizard.intake_kind, kind)
        self.assertIn("<table", wizard.allocation_table)
        self.assertIn("Giữ vật lý, chưa ghi tồn", wizard.allocation_table)
        self.assertEqual(wizard.count_revision, receipt.gs25_count_revision)
        self.assertFalse(receipt.gs25_inventory_transfer_ids)
        wizard.action_confirm()
        self.assertTrue(receipt.gs25_inventory_transfer_ids)
        if accepted:
            receipt.action_gs25_store_accepted()
        for transfer in receipt.gs25_inventory_transfer_ids.with_env(self.env):
            self.assertIn(self.product.name, transfer.gs25_inventory_detail)
            self.assertIn("Vị trí đích", transfer.gs25_inventory_detail)
        with self.assertRaises(ValidationError):
            wizard.action_confirm()

    def test_ux09_10_store_preview(self):
        self._assert_intake_preview(5, 0, "store")

    def test_ux09_10_mixed_preview(self):
        self._assert_intake_preview(3, 2, "both")

    def test_ux09_10_quarantine_preview(self):
        self._assert_intake_preview(0, 5, "quarantine")

    def test_ux12_13_14_shelf_status_and_lot_expiry(self):
        layout = self._shelf_layout()
        lot = self.lots[0]
        rule = self._shelf_rule(layout, minimum=4, target=4, product=self.tracked)
        self.assertEqual(rule.shelf_need_result, "shortage")
        self._put(layout.storage_id, 2, self.tracked, lot)
        self.assertEqual(self._fresh(rule).shelf_need_result, "partial")
        self._put(layout.storage_id, 4, self.tracked, lot)
        self.assertEqual(self._fresh(rule).shelf_need_result, "full")
        action = rule.with_user(self.employee).action_gs25_preview_shelf()
        wizard = self.env[action["res_model"]].with_user(self.employee).browse(action["res_id"])
        self.assertIn(lot.name, wizard.lot_preview)
        self.assertIn("HSD:", wizard.lot_preview)
        picking_action = wizard.action_confirm()
        picking = self.env["stock.picking"].with_user(self.employee).browse(picking_action["res_id"])
        self.assertIn("HSD:", picking.gs25_shelf_lots)
        self.assertLessEqual(picking.create_date, fields.Datetime.now())
        self.assertFalse(picking.date_done)
        picking.action_gs25_cancel_shelf()
        self.assertEqual(picking.state, "cancel")
        self.assertEqual(self._quant(layout.storage_id, self.tracked, lot), (6, 0))
        self._put(layout.shelf_id, 4, self.tracked, lot)
        self.assertEqual(self._fresh(rule).shelf_need_result, "none")
        self.assertIn("Không cần chọn lô", rule.lot_preview)
