from base64 import b64encode
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged

from .test_receiving_shelf import ShelfFixture


@tagged("post_install", "-at_install")
class TestReceivingPosShelf(ShelfFixture, TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager.group_ids = [Command.link(cls.env.ref(
            "gs25_replenishment.group_gs25_replenishment_manager"
        ).id)]
        for product, code in ((cls.product, "RC11-ONE"), (cls.other, "RC11-TWO"), (cls.tracked, "RC11-LOT")):
            product.default_code = code

    def _pos_file(self, receipt, rows):
        text = "receipt_ref,line_no,sale_datetime,product_code,quantity\n"
        text += "\n".join(
            f"{receipt},{number},2024-01-01 09:00:00,{product.default_code},{quantity}"
            for number, (product, quantity) in enumerate(rows, 1)
        )
        record = self.env["gs25.pos.sale.import"].with_user(self.manager).create({
            "warehouse_id": self.nvt.id, "file_name": "rc11.csv", "file_data": b64encode(text.encode()),
            "purpose": "stock",
        })
        record.action_check_data()
        return record

    def _expiry(self, lot, days):
        expiry = fields.Datetime.now() + timedelta(days=days)
        lot.write({"expiration_date": expiry, "removal_date": expiry})

    def test_rc11_fefo_exact_location_and_lot_trace(self):
        layout = self._shelf_layout()
        later, first, expired = self.lots
        for lot, days in ((later, 20), (first, 2), (expired, -1)):
            self._expiry(lot, days)
        # Neither inventory FIFO nor FEFO in a child location may override this allocation.
        self._put(layout.shelf_id, 5, self.tracked, later)
        self._put(layout.shelf_id, 2, self.tracked, first)
        self._put(layout.shelf_id, 15, self.tracked, expired)
        self._put(layout.storage_id, 20, self.tracked, first)
        other_location = self.env["stock.location"].create({
            "name": "Vị trí con của kệ", "usage": "internal", "location_id": layout.shelf_id.id,
        })
        self._put(other_location, 20, self.tracked, first)
        policy = self.env["gs25.receiving.expiry.policy"].create({
            "company_id": self.company.id, "product_id": self.tracked.id, "minimum_days": 30,
        })
        self.assertEqual(policy.minimum_days, 30)
        batch = self._pos_file("RC11-FEFO", [(self.tracked, 4)])
        batch.action_process_stock()
        picking = batch.picking_id
        self.assertEqual((batch.state, picking.state, picking.origin), ("done", "done", batch.name))
        self.assertEqual(picking.location_id, layout.shelf_id)
        self.assertEqual(picking.move_ids.location_id, layout.shelf_id)
        self.assertEqual(picking.move_line_ids.location_id, layout.shelf_id)
        self.assertEqual([(line.lot_id, line.quantity) for line in picking.move_line_ids], [(first, 2), (later, 2)])
        self.assertEqual(self._quant(layout.storage_id, self.tracked, first), (20, 0))
        self.assertEqual(self._quant(other_location, self.tracked, first), (20, 0))
        self.assertEqual(self._quant(layout.shelf_id, self.tracked, expired), (15, 0))

    def test_rc11_partial_shortage_rolls_back_then_same_file_succeeds(self):
        layout = self._shelf_layout()
        rule = self._shelf_rule(layout, minimum=5, target=8, product=self.other)
        self._put(layout.shelf_id, 6)
        self._put(layout.shelf_id, 1, self.other)
        self._put(layout.storage_id, 12, self.other)
        batch = self._pos_file("RC11-RETRY", [(self.product, 3), (self.other, 1), (self.other, 2)])
        with self.assertRaisesRegex(ValidationError, "RC11-TWO.*cần 3, khả dụng 1, thiếu 2"):
            batch.action_process_stock()
        self.assertEqual(batch.state, "checked")
        self.assertFalse(batch.picking_id)
        self.assertFalse(batch.line_ids.filtered("is_processed"))
        self.assertEqual(self._quant(layout.shelf_id), (6, 0))
        self.assertEqual(self._quant(layout.storage_id, self.other), (12, 0))
        self.assertFalse(self.env["stock.picking"].search_count([("origin", "=", batch.name), ("company_id", "=", self.company.id)]))
        refill = self._shelf_picking(rule)
        refill.action_gs25_confirm_shelf()
        batch.action_process_stock()
        self.assertEqual(batch.state, "done")
        self.assertEqual(len(batch.line_ids.filtered("is_processed")), 3)
        self.assertEqual(self._quant(layout.shelf_id), (3, 0))
        self.assertEqual(self._quant(layout.shelf_id, self.other), (5, 0))
        with self.assertRaises(ValidationError):
            batch.action_process_stock()
        self.assertEqual(self.env["stock.picking"].search_count([("origin", "=", batch.name), ("company_id", "=", self.company.id)]), 1)

    def test_rc11_reservations_quarantine_and_draft_scrap(self):
        layout = self._shelf_layout()
        quarantine = self._layout()
        blocked, reserved, free = self.lots
        for lot, days in ((blocked, 2), (reserved, 3), (free, 5)):
            self._expiry(lot, days)
        self._put(layout.shelf_id, 4, self.tracked, blocked)
        self._put(layout.shelf_id, 2, self.tracked, reserved)
        outbound = self._standard_picking(layout.shelf_id, self.env.ref("stock.stock_location_customers"), 6, self.tracked)
        self.assertEqual(outbound.move_ids.quantity, 6)
        self._put(layout.shelf_id, 2, self.tracked, free)
        self._put(quarantine.rejected_id, 10, self.tracked, free)
        self.env["stock.scrap"].create({
            "product_id": self.tracked.id, "product_uom_id": self.tracked.uom_id.id,
            "lot_id": blocked.id, "location_id": layout.shelf_id.id, "scrap_qty": 1, "company_id": self.company.id,
        })
        batch = self._pos_file("RC11-EXCLUDE", [(self.tracked, 3)])
        with self.assertRaisesRegex(ValidationError, "khả dụng 2, thiếu 1"):
            batch.action_process_stock()
        outbound.action_cancel()
        batch.action_process_stock()
        self.assertEqual({line.lot_id: line.quantity for line in batch.picking_id.move_line_ids}, {reserved: 2, free: 1})
        self.assertEqual(self._quant(layout.shelf_id, self.tracked, blocked), (4, 0))
        self.assertEqual(self._quant(quarantine.rejected_id, self.tracked, free), (10, 0))

    def test_rc11_missing_disabled_and_invalid_layout(self):
        self._put(self.nvt.lot_stock_id, 9)
        fallback = self._pos_file("RC11-FALLBACK", [(self.product, 2)])
        fallback.action_process_stock()
        self.assertEqual(fallback.picking_id.location_id, self.nvt.lot_stock_id)
        layout = self._shelf_layout()
        layout.active = False
        inactive = self._pos_file("RC11-INACTIVE", [(self.product, 2)])
        inactive.action_process_stock()
        self.assertEqual(inactive.picking_id.location_id, self.nvt.lot_stock_id)
        layout.active = True
        layout.shelf_id.with_env(self.env).active = False
        invalid = self._pos_file("RC11-INVALID", [(self.product, 2)])
        with self.assertRaisesRegex(ValidationError, "Vị trí phải là vị trí nội bộ"):
            invalid.action_process_stock()
        self.assertFalse(invalid.picking_id)
        self.assertEqual(self._quant(self.nvt.lot_stock_id), (5, 0))

    def test_rc11_excludes_date_check_disposal_lot(self):
        if "gs25.date.check.record" not in self.env:
            self.skipTest("Date Check chưa được cài trên môi trường test.")
        layout = self._shelf_layout()
        self.nvt.lot_stock_id.name = "Tồn kho"
        blocked, free = self.lots[:2]
        for lot, days in ((blocked, 2), (free, 5)):
            self._expiry(lot, days)
            self._put(layout.shelf_id, 4, self.tracked, lot)
        self.employee.group_ids = [
            Command.link(self.env.ref("gs25_date_check.group_gs25_date_check_user").id),
            Command.link(self.env.ref("stock.group_stock_user").id),
        ]
        self.manager.group_ids = [Command.link(self.env.ref("gs25_date_check.group_gs25_date_check_manager").id)]
        record = self.env["gs25.date.check.record"].with_user(self.employee).create({
            "lot_id": blocked.id, "checked_quantity": 2, "quality_result": "bad",
            "proposed_action": "remove", "note": "Bao bì hư hỏng trong tình huống kiểm thử.",
        })
        record._gs25_workflow_write({"inspection_required": False})
        record.action_submit()
        record.with_user(self.manager).action_approve()
        batch = self._pos_file("RC11-DATE-CHECK", [(self.tracked, 4)])
        batch.action_process_stock()
        self.assertEqual({line.lot_id: line.quantity for line in batch.picking_id.move_line_ids}, {blocked: 2, free: 2})
        self.assertEqual(self._quant(layout.shelf_id, self.tracked, blocked), (2, 0))
        self.assertEqual(record.state, "approved")

    def test_w10_core_fallback_pos_keeps_only_eligible_stock(self):
        quarantine = self._layout()
        expired, missing, good = self.lots
        self._expiry(expired, -1)
        missing.write({"expiration_date": False})
        self._expiry(good, 8)
        for lot, quantity in ((expired, 10), (missing, 10), (good, 3)):
            self._put(self.nvt.lot_stock_id, quantity, self.tracked, lot)
        self._put(quarantine.rejected_id, 10, self.tracked, good)
        self.env["stock.scrap"].create({
            "product_id": self.tracked.id, "product_uom_id": self.tracked.uom_id.id, "lot_id": expired.id,
            "location_id": self.nvt.lot_stock_id.id, "scrap_qty": 10, "company_id": self.company.id,
        })
        if "gs25.date.check.record" in self.env:
            inventory = self.env.ref("stock.group_stock_user")
            self.employee.group_ids = [
                Command.link(self.env.ref("gs25_date_check.group_gs25_date_check_user").id),
                Command.link(inventory.id),
            ]
            self.manager.group_ids = [Command.link(self.env.ref("gs25_date_check.group_gs25_date_check_manager").id)]
            hold = self.env["gs25.date.check.record"].with_user(self.employee).create({
                "lot_id": good.id, "checked_quantity": 1, "quality_result": "bad", "proposed_action": "remove",
                "note": "Giữ lại một đơn vị của lô để loại bỏ.",
            })
            hold._gs25_workflow_write({"inspection_required": False})
            hold.action_submit()
            hold.with_user(self.manager).action_approve()
        hold_qty = 1 if "gs25.date.check.record" in self.env else 0
        available = 3 - hold_qty
        stock = self.nvt._gs25_qualified_stock(self.tracked)[self.tracked.id]
        self.assertEqual((stock["physical"], stock["eligible"], stock["available"]), (23, available, available))
        denied = self._pos_file("W10-CORE-FALLBACK-DENIED", [(self.tracked, available + 1)])
        with self.assertRaisesRegex(ValidationError, f"khả dụng {available}, thiếu 1"):
            denied.action_process_stock()
        self.assertFalse(denied.picking_id)
        valid = self._pos_file("W10-CORE-FALLBACK-VALID", [(self.tracked, available)])
        valid.action_process_stock()
        self.assertEqual(valid.picking_id.move_line_ids.lot_id, good)
        self.assertEqual(self._quant(self.nvt.lot_stock_id, self.tracked, expired), (10, 0))
        self.assertEqual(self._quant(self.nvt.lot_stock_id, self.tracked, missing), (10, 0))
        self.assertEqual(self._quant(self.nvt.lot_stock_id, self.tracked, good), (hold_qty, 0))
        self.assertEqual(self._quant(quarantine.rejected_id, self.tracked, good), (10, 0))
