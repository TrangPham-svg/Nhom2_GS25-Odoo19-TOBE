from datetime import timedelta
from time import perf_counter

from lxml import etree
from psycopg2 import IntegrityError

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged

from .test_receiving_stock import ReceivingStockFixture


class ShelfFixture(ReceivingStockFixture):
    def _shelf_layout(self):
        storage, shelf = self.env["stock.location"].create([{
            "name": label, "company_id": self.company.id, "usage": "internal",
            "location_id": self.nvt.lot_stock_id.id,
        } for label in ("Kho lưu trữ RC5", "Kệ bán hàng RC5")])
        return self.env["gs25.receiving.shelf.layout"].with_user(self.manager).create({
            "company_id": self.company.id, "warehouse_id": self.nvt.id, "storage_id": storage.id, "shelf_id": shelf.id,
        })

    def _shelf_rule(self, layout, minimum=10, target=20, product=None, uom=None):
        product = product or self.product
        return self.env["gs25.receiving.shelf.rule"].with_user(self.manager).create({
            "layout_id": layout.id, "product_id": product.id, "uom_id": (uom or product.uom_id).id,
            "minimum_qty": minimum, "target_qty": target,
        })

    def _put(self, location, quantity, product=None, lot=None):
        return self.env["stock.quant"]._update_available_quantity(
            product or self.product, location, quantity, lot_id=lot or self.env["stock.lot"],
        )

    def _shelf_picking(self, rule, actor=None, from_receipt=None):
        actor = actor or self.employee
        approval = rule.with_user(actor).with_context(
            gs25_shelf_source_receipt_id=from_receipt.id if from_receipt else False,
        ).action_gs25_plan_shelf()
        return self.env["stock.picking"].with_user(actor).browse(approval["res_id"])

    def _fresh(self, rule):
        rule.invalidate_recordset()
        return rule

    def _standard_picking(self, source, destination, qty, product=None):
        product = product or self.product
        picking = self.env["stock.picking"].create({
            "picking_type_id": self.nvt.out_type_id.id,
            "location_id": source.id, "location_dest_id": destination.id,
            "move_ids": [Command.create({
                "product_id": product.id, "product_uom": product.uom_id.id, "product_uom_qty": qty,
                "location_id": source.id, "location_dest_id": destination.id, "company_id": self.company.id,
            })],
        })
        picking.action_confirm()
        picking.action_assign()
        return picking


@tagged("post_install", "-at_install")
class TestReceivingShelfPreview(ShelfFixture, TransactionCase):
    def _preview(self, rule, actor=None):
        actor = actor or self.employee
        action = rule.with_user(actor).action_gs25_preview_shelf()
        self.assertEqual(action["target"], "new")
        return self.env[action["res_model"]].with_user(actor).browse(action["res_id"])

    def _pending(self, rule):
        return self.env["stock.picking"].search([
            ("gs25_shelf_rule_id", "=", rule.id), ("state", "not in", ("done", "cancel")),
        ])

    def test_rc10_a_preview_confirmation_and_replay(self):
        layout = self._shelf_layout()
        rule = self._shelf_rule(layout)
        self._put(layout.shelf_id, 5)
        self._put(layout.storage_id, 30)
        preview = self._preview(rule)
        stale_preview = self._preview(rule, self.manager)
        self.assertEqual((preview.product_id, preview.uom_id), (rule.product_id, rule.uom_id))
        self.assertEqual((preview.storage_id, preview.shelf_id, preview.transfer_qty), (layout.storage_id, layout.shelf_id, 15))
        self.assertFalse(self._pending(rule))
        action = preview.action_confirm()
        picking = self._pending(rule)
        self.assertEqual(action["res_id"], picking.id)
        self.assertEqual(picking.move_ids.product_uom_qty, 15)
        self.assertEqual(preview.action_confirm()["res_id"], picking.id)
        with self.assertRaises(ValidationError):
            stale_preview.action_confirm()
        self.assertEqual(self._pending(rule), picking)
        picking.with_user(self.employee).action_gs25_confirm_shelf()
        self.assertEqual(picking.state, "done")
        self.assertEqual(self._fresh(rule).on_shelf_qty, 20)

    def test_rc10_b_stale_lot_and_quantity(self):
        layout = self._shelf_layout()
        rule = self._shelf_rule(layout, minimum=5, target=5, product=self.tracked)
        first, second = self.lots[:2]
        self._put(layout.storage_id, 5, self.tracked, first)
        preview = self._preview(rule)
        self.assertIn(first.name, preview.lot_preview)
        self._put(layout.storage_id, -5, self.tracked, first)
        self._put(layout.storage_id, 5, self.tracked, second)
        with self.assertRaisesRegex(ValidationError, "đề xuất đã thay đổi"):
            preview.action_confirm()
        self.assertFalse(self._pending(rule))
        preview = self._preview(rule)
        self.assertEqual(preview.transfer_qty, 5)
        self.assertIn(second.name, preview.lot_preview)
        self._put(layout.storage_id, -2, self.tracked, second)
        with self.assertRaisesRegex(ValidationError, "đề xuất đã thay đổi"):
            preview.action_confirm()
        self.assertFalse(self._pending(rule))
        preview = self._preview(rule)
        self.assertEqual(preview.transfer_qty, 3)
        action = preview.action_confirm()
        picking = self._pending(rule)
        self.assertEqual(action["res_id"], picking.id)
        self.assertEqual(picking.move_line_ids.lot_id, second)
        self.assertEqual(picking.move_line_ids.quantity, 3)

    def test_rc10_c_permission_and_empty_stock(self):
        layout = self._shelf_layout()
        rule = self._shelf_rule(layout)
        with self.assertRaisesRegex(ValidationError, "không đủ tồn"):
            self._preview(rule)
        self._put(layout.storage_id, 20)
        with self.assertRaises(AccessError):
            self._preview(rule, self.warehouse_user)
        preview = self._preview(rule)
        with self.assertRaises(AccessError):
            preview.with_user(self.manager).action_confirm()
        with self.assertRaises(AccessError):
            preview.with_user(self.warehouse_user).action_confirm()
        with self.assertRaises(AccessError):
            preview.create({"rule_id": rule.id})
        with self.assertRaises(AccessError):
            preview.write({"transfer_qty": 100})
        rule.with_user(self.manager).active = False
        with self.assertRaisesRegex(ValidationError, "ngừng hoạt động"):
            preview.action_confirm()
        self.assertFalse(self._pending(rule))

    def test_rc10_d_business_and_report_views(self):
        rule = self.env["gs25.receiving.shelf.rule"].with_user(self.manager)
        for action_xmlid, planning in (("action_shelf_need", True), ("action_report_shelf_need", False)):
            action = self.env.ref("gs25_receiving." + action_xmlid)
            self.assertEqual(action.search_view_id, self.env.ref("gs25_receiving.view_shelf_need_search"))
            views = rule.get_views(action.views)["views"]
            for view in ("list", "form"):
                arch = etree.fromstring(views[view]["arch"])
                self.assertEqual(bool(arch.xpath("//button[@name='action_gs25_preview_shelf']")), planning)
                self.assertEqual(arch.get("create"), "false")
            self.assertEqual(etree.fromstring(views["list"]["arch"]).get("js_class"), "gs25_shelf_need_list")
        config_view = self.env.ref("gs25_receiving.view_shelf_rule_config")
        self.assertNotIn("gs25_shelf_need_list", config_view.arch)

    def test_dashboard_shelf_batch_matches_individual_snapshots(self):
        layout = self._shelf_layout()
        plain = self._shelf_rule(layout)
        tracked = self._shelf_rule(layout, product=self.tracked)
        self._put(layout.shelf_id, 5)
        self._put(layout.storage_id, 20)
        self._put(layout.storage_id, 8, self.tracked, self.lots[0])
        self._shelf_picking(plain)

        rules = (plain | tracked).with_user(self.manager)
        batched = rules._gs25_read_shelf_snapshots()
        technical = rules.sudo().with_context({}, allowed_company_ids=[self.company.id])
        self.assertEqual(batched, {rule.id: rule._gs25_shelf_snapshot() for rule in technical})
        self.assertGreater(batched[plain.id]["inbound"], 0)
        self.assertEqual(batched[tracked.id]["inbound"], 0)


@tagged("post_install", "-at_install")
class TestReceivingShelf(ShelfFixture, TransactionCase):
    def test_w10_core_shelf_and_dw_expiry(self):
        layout = self._shelf_layout()
        expired, near_expiry, good = self.lots
        now = fields.Datetime.now()
        for lot, days in ((expired, -1), (near_expiry, 1), (good, 30)):
            lot.write({"expiration_date": now + timedelta(days=days), "removal_date": now + timedelta(days=days)})
        self._put(layout.shelf_id, 5, self.tracked, expired)
        self._put(layout.shelf_id, 1, self.tracked, near_expiry)
        self._put(layout.storage_id, 4, self.tracked, good)
        rule = self._shelf_rule(layout, minimum=3, target=8, product=self.tracked)
        self.assertEqual((rule.on_shelf_qty, rule.eligible_shelf_qty, rule.need_qty,
                          rule.available_qty, rule.transfer_qty, rule.remaining_qty), (6, 1, 7, 4, 4, 3))
        picking = self._shelf_picking(rule)
        self.assertEqual((self._fresh(rule).inbound_qty, self._fresh(rule).effective_qty), (4, 5))
        picking.action_gs25_confirm_shelf()
        self.assertEqual((self._fresh(rule).eligible_shelf_qty, self._fresh(rule).inbound_qty), (5, 0))

        self.env["gs25.receiving.expiry.policy"].create({
            "company_id": self.company.id, "product_id": self.tracked.id, "minimum_days": 3,
        })
        returned = self.env["stock.location"].create({
            "name": "W10 hàng trả", "location_id": self.dw.lot_stock_id.id,
            "usage": "internal", "company_id": self.company.id,
        })
        self.env["gs25.receiving.resolution.policy"].create({
            "company_id": self.company.id, "dw_return_location_id": returned.id,
        })
        self._put(self.dw.lot_stock_id, 30, self.tracked, near_expiry)
        self._put(self.dw.lot_stock_id, 25, self.tracked, good)
        self._put(returned, 20, self.tracked, good)
        stock = self.dw._gs25_qualified_stock(self.tracked, supply=True)
        self.assertEqual((stock[self.tracked.id]["physical"], stock[self.tracked.id]["eligible"]), (75, 25))
        self.assertEqual([(quant.lot_id, qty) for quant, qty in
                          self.dw._gs25_qualified_allocations(self.tracked, stock)[self.tracked.id]], [(good, 25)])

    def test_rc5_a_layout_and_threshold_permissions(self):
        layout = self._shelf_layout()
        rule = self._shelf_rule(layout)
        self.assertEqual(rule.with_user(self.employee).warehouse_id, self.nvt)
        with self.assertRaises(AccessError):
            rule.with_user(self.employee).write({"minimum_qty": 1})
        with self.assertRaises(AccessError):
            rule.with_user(self.warehouse_user).action_gs25_plan_shelf()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            layout.storage_id = layout.shelf_id
        config = self._layout()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            layout.write({"storage_id": config.rejected_id.id})
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            layout.write({"storage_id": self.dw.lot_stock_id.id})
        invalid = self.env["stock.location"].create({
            "name": "Không hoạt động RC5 fixture", "location_id": self.nvt.lot_stock_id.id,
            "usage": "internal", "company_id": self.company.id, "active": False,
        })
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            layout.shelf_id = invalid
        other = self.env["res.company"].create({"name": "RC5 ngoài công ty"})
        outside_loc = self.env["stock.location"].create({"name": "Ngoài công ty", "usage": "internal", "company_id": other.id})
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            layout.shelf_id = outside_loc
        outsider = self.env["res.users"].create({
            "name": "NVT ngoài công ty", "login": "rc5_external_fixture", "company_id": other.id,
            "company_ids": [Command.set(other.ids)],
            "group_ids": [Command.link(self.env.ref("gs25_receiving.group_receiving_user").id)],
        })
        foreign_rule = rule.with_user(outsider).with_context(allowed_company_ids=other.ids)
        self.assertFalse(foreign_rule.has_access("read"))
        with self.assertRaises(AccessError):
            foreign_rule.action_gs25_plan_shelf()
        for values in ({"minimum_qty": -1}, {"target_qty": 9}, {"uom_id": self.env.ref("uom.product_uom_kgm").id}):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                rule.write(values)
        with self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self._shelf_rule(layout)

    def test_rc5_b_untracked_need_and_native_shelf_transfer(self):
        layout = self._shelf_layout()
        rule = self._shelf_rule(layout)
        self._put(layout.shelf_id, 5)
        self._put(layout.storage_id, 30)
        self.assertEqual((rule.on_shelf_qty, rule.inbound_qty, rule.outbound_qty, rule.need_qty, rule.transfer_qty),
                         (5, 0, 0, 15, 15))
        picking = self._shelf_picking(rule)
        self.assertEqual(picking.gs25_shelf_created_by, self.employee)
        self.assertNotEqual(picking.state, "done")
        self.assertEqual(self._quant(layout.storage_id), (30, 15))
        self.assertEqual(self._quant(layout.shelf_id), (5, 0))
        self.assertEqual((self._fresh(rule).inbound_qty, rule.need_qty), (15, 0))
        with self.assertRaises(ValidationError):
            self._shelf_picking(rule)
        with self.assertRaises(ValidationError):
            picking.sudo().button_validate()
        with self.assertRaises(ValidationError):
            picking.sudo().move_ids._action_done()
        with self.assertRaises(AccessError):
            picking.sudo().action_cancel()
        with self.assertRaises(AccessError):
            picking.with_user(self.warehouse_user).action_gs25_confirm_shelf()
        picking.action_gs25_confirm_shelf()
        self.assertEqual(picking.state, "done")
        self.assertEqual(self._quant(layout.storage_id), (15, 0))
        self.assertEqual(self._quant(layout.shelf_id), (20, 0))
        self.assertFalse(picking.sudo().gs25_proposal_id)
        with self.assertRaises(ValidationError):
            picking.action_gs25_confirm_shelf()
        with self.assertRaises(AccessError):
            picking.sudo().move_line_ids.write({"quantity": 16})
        unmanaged = self._standard_picking(layout.storage_id, layout.shelf_id, 1)
        with self.assertRaises(ValidationError):
            unmanaged.button_validate()
        print("RC5_EVIDENCE untracked", layout.storage_id.complete_name, "30->15", layout.shelf_id.complete_name,
              "5->20", picking.name)

    def test_rc5_c_short_supply_cancel_and_changed_configuration(self):
        layout = self._shelf_layout()
        rule = self._shelf_rule(layout)
        self._put(layout.shelf_id, 5)
        with self.assertRaises(ValidationError):
            self._shelf_picking(rule)
        self._put(layout.storage_id, 8)
        self.assertEqual((self._fresh(rule).transfer_qty, rule.remaining_qty), (8, 7))
        picking = self._shelf_picking(rule)
        self.assertEqual(self._quant(layout.storage_id), (8, 8))
        self.assertEqual(self._fresh(rule).remaining_qty, 7)
        with self.assertRaisesRegex(ValidationError, "phiếu bổ sung kệ đang chờ"):
            layout.active = False
        picking.action_gs25_cancel_shelf()
        self.assertEqual(self._quant(layout.storage_id), (8, 0))
        self.assertEqual((self._fresh(rule).inbound_qty, rule.transfer_qty), (0, 8))
        rule.minimum_qty = 5
        self.assertEqual(rule.need_qty, 0)
        with self.assertRaises(ValidationError):
            self._shelf_picking(rule)

    def test_rc5_d_fefo_filters_expiry_reservations_quarantine_and_scrap(self):
        layout = self._shelf_layout()
        quarantine = self._layout()
        rule = self._shelf_rule(layout, minimum=5, target=8, product=self.tracked)
        self.env["gs25.receiving.expiry.policy"].with_user(self.manager).create({
            "company_id": self.company.id, "product_id": self.tracked.id, "minimum_days": 2,
        })
        now = fields.Datetime.now()
        lots = self.lots | self.env["stock.lot"].create([{
            "name": name, "product_id": self.tracked.id, "company_id": self.company.id,
        } for name in ("Dưới ngưỡng", "Đang giữ chỗ", "Đang loại bỏ", "Chỉ tồn cách ly")])
        offsets = ((4, 3), (10, 1), (-1, -2), (1, -1), (5, 0), (6, 0), (7, 0))
        for lot, (expiry, removal) in zip(lots, offsets):
            lot.write({"expiration_date": now + timedelta(days=expiry), "removal_date": now + timedelta(days=removal)})
        before = [(lot.expiration_date, lot.removal_date) for lot in lots]
        for lot, quantity in zip(lots[:6], (6, 5, 100, 100, 4, 5)):
            self._put(layout.storage_id, quantity, self.tracked, lot)
        self._put(quarantine.rejected_id, 100, self.tracked, lots[6])
        reserved = self._standard_picking(layout.storage_id, self.env.ref("stock.stock_location_customers"), 4, self.tracked)
        # Native removal can choose an expired lot, so create a known exact reservation for this fixture.
        reserved.move_ids.picked = False
        reserved.move_ids._do_unreserve()
        self.env["stock.move.line"].create({
            "move_id": reserved.move_ids.id, "picking_id": reserved.id, "company_id": self.company.id,
            "product_id": self.tracked.id, "product_uom_id": self.tracked.uom_id.id, "lot_id": lots[4].id,
            "location_id": layout.storage_id.id, "location_dest_id": reserved.location_dest_id.id, "quantity": 4,
        })
        self.env["stock.scrap"].create({
            "product_id": self.tracked.id, "product_uom_id": self.tracked.uom_id.id, "lot_id": lots[5].id,
            "location_id": layout.storage_id.id, "scrap_qty": 5, "company_id": self.company.id,
        })
        self.assertEqual(rule.available_qty, 11)
        self.assertIn("Hết hạn", rule.lot_preview)
        self.assertIn("Đang chờ loại bỏ", rule.lot_preview)
        picking = self._shelf_picking(rule)
        self.assertEqual(picking.sudo().gs25_shelf_plan, [
            {"lot_id": lots[1].id, "quantity": 5}, {"lot_id": lots[0].id, "quantity": 3},
        ])
        picking.action_gs25_confirm_shelf()
        self.assertEqual(self._quant(layout.shelf_id, self.tracked, lots[1]), (5, 0))
        self.assertEqual(self._quant(layout.shelf_id, self.tracked, lots[0]), (3, 0))
        self.assertEqual(self._quant(quarantine.rejected_id, self.tracked, lots[6]), (100, 0))
        self.assertEqual([(lot.expiration_date, lot.removal_date) for lot in lots], before)
        print("RC5_EVIDENCE fefo", lots[1].name, "storage 5->0 shelf 0->5", lots[0].name,
              "storage 6->3 shelf 0->3", picking.name)

    def test_rc5_e_expiry_and_location_rechecked_on_open_picking(self):
        layout = self._shelf_layout()
        rule = self._shelf_rule(layout, minimum=2, target=5, product=self.tracked)
        lot = self.lots[0]
        self._put(layout.storage_id, 5, self.tracked, lot)
        picking = self._shelf_picking(rule)
        lot.expiration_date = fields.Datetime.now() - timedelta(hours=2)
        with self.assertRaisesRegex(ValidationError, "Lô dự kiến"):
            picking.action_gs25_confirm_shelf()
        self.assertEqual(self._quant(layout.storage_id, self.tracked, lot), (5, 5))
        self.assertEqual(self._quant(layout.shelf_id, self.tracked, lot), (0, 0))
        with self.assertRaises(ValidationError):
            layout.shelf_id = self.nvt.lot_stock_id
        picking.action_gs25_cancel_shelf()
        self.assertEqual(self._quant(layout.storage_id, self.tracked, lot), (5, 0))
        self.assertEqual(self._fresh(rule).transfer_qty, 0)

    def test_rc5_f_outbound_commitments_not_counted_twice(self):
        layout = self._shelf_layout()
        rule = self._shelf_rule(layout)
        dest = self.env.ref("stock.stock_location_customers")
        self._put(layout.shelf_id, 5)
        direct = self._standard_picking(layout.shelf_id, dest, 3)
        sale = self._standard_picking(self.nvt.lot_stock_id, dest, 2)
        self.assertEqual(direct.move_ids.quantity, 3)
        self.assertEqual(sale.move_line_ids.location_id, layout.shelf_id)
        self._put(layout.storage_id, 30)
        self.assertEqual((rule.on_shelf_qty, rule.outbound_qty, rule.effective_qty, rule.need_qty), (5, 5, 0, 20))

    def test_rc5_g_live_stock_and_integrations_after_rc3(self):
        layout = self._shelf_layout()
        quarantine = self._layout()
        self.nvt.lot_stock_id.name = "Tồn kho"
        lot = self.lots[0]
        expiry = lot.expiration_date
        rule = self._shelf_rule(layout, minimum=4, target=7, product=self.tracked)
        route = self.env["stock.route"].search([
            ("supplied_wh_id", "=", self.nvt.id), ("supplier_wh_id", "=", self.dw.id),
        ], limit=1)
        orderpoint = self.env["stock.warehouse.orderpoint"].create({
            "gs25_is_replenishment": True, "product_id": self.tracked.id, "company_id": self.company.id,
            "warehouse_id": self.nvt.id, "location_id": self.nvt.lot_stock_id.id, "route_id": route.id,
            "product_min_qty": 15, "product_max_qty": 20,
        })
        _dw, receipt, _move = self._prepared(13, 13, 10, 3, self.tracked, lot, "match")
        self._isolate(receipt, 3)
        receipt.action_gs25_finalize_receipt()
        self.assertEqual(self._fresh(rule).transfer_qty, 0)
        receipt.action_gs25_store_accepted()
        self.assertEqual(self._quant(layout.storage_id, self.tracked, lot), (10, 0))
        self.assertEqual(self._quant(quarantine.rejected_id, self.tracked, lot), (3, 0))
        self.assertEqual(receipt.action_gs25_need_after_storage()["domain"], [("id", "in", rule.ids)])
        self.assertEqual(orderpoint.qty_forecast, 10)
        picking = self._shelf_picking(rule, from_receipt=receipt)
        self.assertEqual(picking.gs25_shelf_source_receipt_id, receipt)
        orderpoint.invalidate_recordset(["qty_forecast"])
        self.assertEqual(orderpoint.qty_forecast, 10)
        picking.action_gs25_confirm_shelf()
        self.assertEqual(self._quant(layout.storage_id, self.tracked, lot), (3, 0))
        self.assertEqual(self._quant(layout.shelf_id, self.tracked, lot), (7, 0))
        orderpoint.invalidate_recordset(["qty_forecast"])
        self.assertEqual(orderpoint.qty_forecast, 10)
        self.assertEqual(orderpoint._gs25_get_suggested_qty(), 10)
        self.assertEqual(lot.expiration_date, expiry)
        if "gs25.date.check.record" in self.env:
            lot.invalidate_recordset(["gs25_nvt_quantity"])
            self.assertEqual(lot.gs25_nvt_quantity, 10)
            self.assertEqual(lot._get_gs25_nvt_quants().location_id, layout.storage_id | layout.shelf_id)
        Pos = self.env["gs25.pos.sale.import"].new({"name": "POS RC5 fixture", "company_id": self.company.id})
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            Pos._gs25_create_sale_picking(self.nvt, {self.tracked: 11})
        with self.assertRaisesRegex(ValidationError, "thiếu 3"), self.env.cr.savepoint():
            Pos._gs25_create_sale_picking(self.nvt, {self.tracked: 10})
        sale = Pos._gs25_create_sale_picking(self.nvt, {self.tracked: 7})
        self.assertEqual(sale.move_line_ids.location_id, layout.shelf_id)
        self.assertEqual(self._quant(layout.storage_id, self.tracked, lot), (3, 0))
        self.assertEqual(self._quant(layout.shelf_id, self.tracked, lot), (0, 0))
        orderpoint.invalidate_recordset(["qty_forecast"])
        self.assertEqual(orderpoint.qty_forecast, 3)
        self.assertEqual(self._quant(quarantine.rejected_id, self.tracked, lot), (3, 0))
        print("RC5_EVIDENCE integration", receipt.name, picking.name, "storage 10->3 shelf 0->7",
              "NVT forecast 10->10", sale.name)

    def test_rc5_h_compatible_unit_without_rounding_over_available(self):
        layout = self._shelf_layout()
        box = self.env["uom.uom"].create({
            "name": "Hộp RC5 fixture", "relative_uom_id": self.product.uom_id.id, "relative_factor": 4,
        })
        rule = self._shelf_rule(layout, minimum=1, target=2, uom=box)
        self._put(layout.storage_id, 6)
        self.assertEqual(rule.transfer_qty, 1.5)
        picking = self._shelf_picking(rule)
        self.assertEqual(picking.sudo().move_ids.product_uom_qty, 6)
        picking.action_gs25_confirm_shelf()
        self.assertEqual(self._quant(layout.shelf_id)[0] + self._quant(layout.storage_id)[0], 6)

    def test_rc7_pos_refuses_expired_lot_in_sellable_child(self):
        layout = self._shelf_layout()
        quarantine = self._layout()
        expired, fresh = self.lots[:2]
        expired.expiration_date = fields.Datetime.subtract(fields.Datetime.now(), days=1)
        self._put(layout.shelf_id, 4, self.tracked, expired)
        self._put(quarantine.rejected_id, 4, self.tracked, fresh)
        before = self.env["stock.picking"].search_count([("company_id", "=", self.company.id)])
        pos = self.env["gs25.pos.sale.import"].new({"name": "POS RC7 hết hạn", "company_id": self.company.id})
        with self.assertRaisesRegex(ValidationError, "hết hạn"), self.env.cr.savepoint():
            pos._gs25_create_sale_picking(self.nvt, {self.tracked: 4})
        self.assertEqual(self.env["stock.picking"].search_count([("company_id", "=", self.company.id)]), before)
        self.assertEqual(self._quant(layout.shelf_id, self.tracked, expired), (4, 0))
        self.assertEqual(self._quant(quarantine.rejected_id, self.tracked, fresh), (4, 0))

    def test_rc5_i_date_check_disposal_proposal_blocks_lot(self):
        if "gs25.date.check.record" not in self.env:
            self.skipTest("Date Check chưa được cài trên môi trường test.")
        layout = self._shelf_layout()
        self.nvt.lot_stock_id.name = "Tồn kho"
        rule = self._shelf_rule(layout, minimum=2, target=4, product=self.tracked)
        lot = self.lots[0]
        self._put(layout.storage_id, 6, self.tracked, lot)
        picking = self._shelf_picking(rule)
        inventory = self.env.ref("stock.group_stock_user")
        self.employee.group_ids = [
            Command.link(self.env.ref("gs25_date_check.group_gs25_date_check_user").id), Command.link(inventory.id),
        ]
        self.manager.group_ids = [
            Command.link(self.env.ref("gs25_date_check.group_gs25_date_check_manager").id), Command.link(inventory.id),
        ]
        record = self.env["gs25.date.check.record"].with_user(self.employee).create({
            "lot_id": lot.id, "checked_quantity": 4, "quality_result": "bad", "proposed_action": "remove",
            "note": "Bao bì hư hỏng trong tình huống kiểm thử.",
        })
        record._gs25_workflow_write({"inspection_required": False})
        record.action_submit()
        record.with_user(self.manager).action_approve()
        self.assertEqual(record.state, "approved")
        self.assertIn("Đang chờ loại bỏ", self._fresh(rule).lot_preview)
        with self.assertRaisesRegex(ValidationError, "không còn đủ tồn khả dụng"):
            picking.action_gs25_confirm_shelf()
        self.assertEqual(self._quant(layout.storage_id, self.tracked, lot), (6, 4))
        self.assertEqual(self._quant(layout.shelf_id, self.tracked, lot), (0, 0))


@tagged("post_install", "-at_install")
class TestReceivingShelfSearch(ShelfFixture, TransactionCase):
    def test_rc9_filters_follow_stock_and_pending_transfer(self):
        layout = self._shelf_layout()
        short = self._shelf_rule(layout)
        covered = self._shelf_rule(layout, product=self.other)
        self._put(layout.shelf_id, 5)
        self._put(layout.shelf_id, 10, self.other)
        self._put(layout.storage_id, 8)
        rules = self.env["gs25.receiving.shelf.rule"].with_user(self.employee)

        def search(field, operator, value):
            return rules.search([("layout_id", "=", layout.id), (field, operator, value)])

        self.assertEqual(search("need_qty", ">", 0).ids, short.ids)
        self.assertEqual(search("transfer_qty", ">", 0).ids, short.ids)
        self.assertEqual(search("remaining_qty", ">", 0).ids, short.ids)
        self.assertFalse(search("inbound_qty", ">", 0))
        self.assertEqual(search("need_qty", "=", 0).ids, covered.ids)
        self.assertEqual(search("transfer_qty", ">=", 8).ids, short.ids)
        picking = self._shelf_picking(short)
        self.env.invalidate_all()
        self.assertFalse(search("need_qty", ">", 0))
        self.assertEqual(search("inbound_qty", ">", 0).ids, short.ids)
        self.assertEqual(search("remaining_qty", ">", 0).ids, short.ids)
        picking.action_gs25_confirm_shelf()
        self.env.invalidate_all()
        self.assertFalse(search("inbound_qty", ">", 0))
        self.assertFalse(search("remaining_qty", ">", 0))
        self.assertEqual(set(search("need_qty", "=", 0).ids), set((short | covered).ids))

    def test_rc9_search_group_order_and_access(self):
        layout = self._shelf_layout()
        self.product.default_code = "RC9-SEARCH"
        first = self._shelf_rule(layout)
        second = self._shelf_rule(layout, target=30, product=self.tracked)
        self._put(layout.storage_id, 8)
        self._put(layout.storage_id, 15, self.tracked, self.lots[0])
        rules = self.env["gs25.receiving.shelf.rule"].with_user(self.employee)
        domain = [("layout_id", "=", layout.id)]
        for field in ("need_qty", "transfer_qty"):
            page = rules.web_search_read(domain, {"id": {}, field: {}}, limit=1, order=field + " DESC")
            self.assertEqual((page["records"][0]["id"], page["length"]), (second.id, 2))
            self.assertEqual(rules.search(domain, order=field + " DESC", offset=1, limit=1).ids, first.ids)
            self.assertTrue(rules.fields_get([field], ["sortable", "searchable"])[field]["sortable"])
        self.assertEqual(rules.search(domain + [("product_id.default_code", "ilike", "rc9-search")]).ids, first.ids)
        self.assertEqual(rules.search(domain + [("product_id.name", "ilike", "sandwich")]).ids, second.ids)
        category = second.product_categ_id
        self.assertEqual(rules.search(domain + [("product_categ_id", "=", category.id)]).ids, second.ids)
        group = rules.web_read_group(domain + [("need_qty", ">", 0)], ["product_categ_id"], order="transfer_qty DESC")
        self.assertIn(category.id, [g["product_categ_id"][0] for g in group["groups"] if g["product_categ_id"]])
        with self.assertRaises(AccessError):
            rules.with_user(self.warehouse_user).search([("transfer_qty", ">", 0)])
        outside_company = self.env["res.company"].create({"name": "RC9 ngoài công ty"})
        outsider = self.env["res.users"].create({
            "name": "Nhân viên kệ ngoài công ty", "login": "rc9_foreign_employee",
            "company_id": outside_company.id, "company_ids": [Command.set(outside_company.ids)],
            "group_ids": [Command.link(self.env.ref("gs25_receiving.group_receiving_user").id)],
        })
        outside_rules = rules.with_user(outsider).with_context(allowed_company_ids=outside_company.ids)
        self.assertFalse(outside_rules.search(domain + [("need_qty", ">", 0)], order="need_qty DESC"))
        search_view = self.env.ref("gs25_receiving.view_shelf_need_search")
        for action in ("action_shelf_need", "action_report_shelf_need"):
            self.assertEqual(self.env.ref("gs25_receiving." + action).search_view_id, search_view)
        views = rules.get_views([(search_view.id, "search"),
                                 (self.env.ref("gs25_receiving.view_shelf_need_list").id, "list")])
        metadata = views["models"][rules._name]["fields"]
        self.assertTrue(metadata["need_qty"]["sortable"])
        self.assertTrue(metadata["transfer_qty"]["sortable"])
        filters = etree.fromstring(views["views"]["search"]["arch"]).xpath("//filter[@domain]/@name")
        self.assertEqual(set(filters), {"shelf_need", "shelf_transfer", "shelf_shortage", "shelf_inbound", "shelf_no_need"})

    def test_rc9_filtered_list_with_200_products(self):
        layout = self._shelf_layout()
        products = self.env["product.product"].create([
            {"name": "Sản phẩm RC9 %03d" % index, "is_storable": True,
             "tracking": "lot", "use_expiration_date": True} for index in range(200)
        ])
        Model = self.env["gs25.receiving.shelf.rule"]
        rules = Model.with_user(self.manager).create([
            {"layout_id": layout.id, "product_id": product.id, "uom_id": product.uom_id.id,
             "minimum_qty": 2, "target_qty": 10}
            for product in products
        ])
        lots = self.env["stock.lot"].create([
            {"name": "RC9-%s-%s" % (product.id, day), "product_id": product.id, "company_id": self.company.id,
             "expiration_date": fields.Datetime.now() + timedelta(days=day)}
            for product in products[:100] for day in (7, 14)
        ])
        for lot in lots:
            self._put(layout.storage_id, 2, lot.product_id, lot)
        self.env.invalidate_all()
        start = perf_counter()
        result = Model.with_user(self.employee).web_search_read(
            [("layout_id", "=", layout.id), ("need_qty", ">", 0), ("transfer_qty", ">", 0)],
            {"id": {}, "need_qty": {}, "transfer_qty": {}}, order="transfer_qty DESC", limit=80,
        )
        elapsed = perf_counter() - start
        self.assertEqual((result["length"], len(result["records"])), (100, 80))
        self.assertEqual([r["id"] for r in result["records"]], rules[:80].ids)
        self.assertTrue(all(r["transfer_qty"] == 4 for r in result["records"]))
        print("RC9_EVIDENCE 200 rules, 2 filters, live sort and count: %.3f s" % elapsed, flush=True)
