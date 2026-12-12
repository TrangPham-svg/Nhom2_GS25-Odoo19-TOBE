from base64 import b64encode
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged("post_install", "-at_install")
class TestWeek10Security(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        test_company = cls.env["res.company"].create({"name": "W10 SEC fixture"})
        cls.company = test_company
        cls.env = cls.env(context={"allowed_company_ids": test_company.ids, "tracking_disable": True,
                                   "no_reset_password": True})
        Warehouse = cls.env["stock.warehouse"]
        cls.nvt, cls.dw = Warehouse.create([
            {"name": "SEC NVT", "code": "NVT", "company_id": test_company.id},
            {"name": "SEC DW", "code": "DW", "company_id": test_company.id},
        ])
        test_company.write({"gs25_store_warehouse_id": cls.nvt.id, "gs25_central_warehouse_id": cls.dw.id})
        rp = "gs25_replenishment.group_gs25_replenishment_"
        rc = "gs25_receiving.group_receiving_"
        dc = "gs25_date_check.group_gs25_date_check_"
        has_dc = "gs25.date.check.record" in cls.env

        def actor(login, *groups):
            return new_test_user(cls.env, login="sec_" + login, groups=",".join(groups),
                                 company_id=test_company.id, company_ids=[(6, 0, test_company.ids)])

        cls.admin = actor("trang", "base.group_system", "stock.group_stock_manager")
        cls.manager = actor("anh", rp + "manager", rc + "manager", *((dc + "manager",) if has_dc else ()))
        nvt_groups = (rp + "user", rc + "user", *((dc + "user",) if has_dc else ()))
        cls.staff = [actor(login, *nvt_groups) for login in ("hoai", "lien", "linh")]
        cls.warehouse = actor("diep", rp + "central", rc + "warehouse")
        cls.product = cls.env["product.product"].create({
            "name": "SEC fixture", "default_code": "SEC-PROD", "is_storable": True,
        })
        Quant = cls.env["stock.quant"]
        for warehouse in cls.nvt | cls.dw:
            Quant._update_available_quantity(cls.product, warehouse.lot_stock_id, 8)
        cls.nvt_quant = Quant.search([("product_id", "=", cls.product.id), ("location_id", "=", cls.nvt.lot_stock_id.id)])
        cls.dw_quant = Quant.search([("product_id", "=", cls.product.id), ("location_id", "=", cls.dw.lot_stock_id.id)])

    def test_inventory_count_scope_apply_and_export_by_role(self):
        for employee in self.staff:
            employee.group_ids |= self.env.ref("base.group_allow_export")
            count = self.nvt_quant.with_user(employee).with_context(inventory_mode=True)
            count.write({"inventory_quantity": 7})
            with self.assertRaises(AccessError), self.cr.savepoint():
                count.action_apply_inventory()
            with self.assertRaises(AccessError):
                self.dw_quant.with_user(employee).export_data(["quantity"])
            with self.assertRaises(AccessError):
                count.write({"quantity": 30})
        self.assertEqual(self.nvt_quant.quantity, 8)
        self.assertEqual(self.dw_quant.with_user(self.warehouse).quantity, 8)
        self.assertFalse(self.nvt_quant.with_user(self.warehouse).has_access("read"))
        for actor, allowed, forbidden in (
            (self.manager, self.nvt_quant, self.dw_quant),
            (self.warehouse, self.dw_quant, self.nvt_quant),
        ):
            actor.group_ids |= self.env.ref("base.group_allow_export")
            self.assertEqual(allowed.with_user(actor).export_data(["quantity"])["datas"], [[8.0]])
            with self.assertRaises(AccessError):
                forbidden.with_user(actor).export_data(["quantity"])
        dw_count = self.dw_quant.with_user(self.warehouse).with_context(inventory_mode=True)
        dw_count.inventory_quantity = 6
        with self.assertRaises(AccessError), self.cr.savepoint():
            dw_count.action_apply_inventory()
        self.nvt_quant.with_user(self.manager).with_context(inventory_mode=True).action_apply_inventory()
        self.dw_quant.with_user(self.admin).with_context(inventory_mode=True).action_apply_inventory()
        self.assertEqual((self.nvt_quant.quantity, self.dw_quant.quantity), (7, 6))

    def test_employee_cannot_create_native_picking_or_scrap(self):
        vals = {"picking_type_id": self.nvt.int_type_id.id, "company_id": self.company.id,
                "location_id": self.nvt.lot_stock_id.id, "location_dest_id": self.nvt.wh_input_stock_loc_id.id}
        for actor in self.staff + [self.warehouse]:
            with self.assertRaises(AccessError):
                self.env["stock.picking"].with_user(actor).create(vals)
        shelf = self.env["stock.location"].create({
            "name": "SEC kệ", "location_id": self.nvt.lot_stock_id.id, "usage": "internal",
            "company_id": self.company.id,
        })
        storage = self.env["stock.location"].create({
            "name": "SEC lưu trữ", "location_id": self.nvt.lot_stock_id.id, "usage": "internal",
            "company_id": self.company.id,
        })
        self.env["gs25.receiving.shelf.layout"].create({
            "company_id": self.company.id, "warehouse_id": self.nvt.id, "storage_id": storage.id, "shelf_id": shelf.id,
        })
        with self.assertRaises(AccessError):
            self.env["stock.picking"].with_user(self.manager).create(
                dict(vals, location_id=storage.id, location_dest_id=shelf.id),
            )
        scrap = self.env["stock.scrap"].create({
            "company_id": self.company.id, "product_id": self.product.id, "scrap_qty": 1,
            "location_id": self.nvt.lot_stock_id.id,
        })
        for actor in self.staff + [self.warehouse, self.manager]:
            with self.assertRaises(AccessError):
                scrap.with_user(actor).do_scrap()
        self.assertEqual(self.nvt_quant.quantity, 8)

    def test_master_data_and_pos_attachment(self):
        pos = self.env["gs25.pos.sale.import"].with_user(self.manager).create({
            "warehouse_id": self.nvt.id, "purpose": "historical", "file_name": "sec.csv",
            "file_data": b64encode(b"receipt_ref,line_no,sale_datetime,product_code,quantity"),
        })
        attachment = self.env["ir.attachment"].search([
            ("res_model", "=", pos._name), ("res_field", "=", "file_data"), ("res_id", "=", pos.id),
        ])
        self.assertTrue(attachment)
        self.assertTrue(attachment.with_user(self.manager).has_access("read"))
        with self.assertRaises(AccessError):
            attachment.with_user(self.manager).generate_access_token()
        message = pos.with_user(self.manager).message_post(body="POS fixture")
        explicit = pos.with_user(self.manager).with_context(mail_notify_force_send=False).message_notify(
            partner_ids=self.staff[1].partner_id.ids, subject="Không gửi dữ liệu POS", body="Fixture riêng",
        )
        self.assertFalse(explicit.notification_ids)
        for actor in self.staff + [self.warehouse]:
            self.assertFalse(pos.with_user(actor).has_access("read"))
            self.assertFalse(attachment.with_user(actor).has_access("read"))
            self.assertFalse(message.with_user(actor).has_access("read"))
            with self.assertRaises(AccessError):
                self.product.with_user(actor).write({"barcode": "SEC-UNAUTH"})
        self.product.with_user(self.admin).write({"barcode": "SEC-ADMIN"})
        self.assertEqual(self.product.barcode, "SEC-ADMIN")

    def test_dw_with_historical_date_check_group_cannot_open_records(self):
        if "gs25.date.check.record" not in self.env:
            self.skipTest("Cần Date Check để kiểm quyền kiêm nhiệm.")
        dc = "gs25_date_check.group_gs25_date_check_"
        lot_product = self.env["product.product"].create({
            "name": "SEC date lot", "is_storable": True, "tracking": "lot", "use_expiration_date": True,
        })
        lot = self.env["stock.lot"].create({
            "name": "SEC lot", "product_id": lot_product.id, "company_id": self.company.id,
            "expiration_date": fields.Datetime.now() + timedelta(days=3),
        })
        self.env["stock.quant"]._update_available_quantity(lot_product, self.nvt.lot_stock_id, 2, lot_id=lot)
        former_dw_groups = self.warehouse.group_ids
        self.warehouse.group_ids = [Command.set(self.env.ref(dc + "user").ids)]
        record = self.env["gs25.date.check.record"].with_user(self.warehouse).create({
            "lot_id": lot.id, "quality_result": "good",
        })
        record.action_gs25_take_snapshot()
        with self.assertRaises(ValidationError):
            record.action_submit()
        evidence = self.env["ir.attachment"].with_user(self.warehouse).create({
            "name": "sec-dc.txt", "raw": b"Evidence fixture", "res_model": record._name, "res_id": record.id,
        })
        with self.assertRaises(AccessError):
            evidence.with_user(self.staff[1])._can_return_content("raw")
        self.warehouse.group_ids = [Command.set((former_dw_groups | self.env.ref(dc + "manager")).ids)]
        self.assertFalse(record.with_user(self.warehouse).has_access("read"))
        self.assertFalse(record.sudo().current_inspection_line_ids.with_user(self.warehouse).has_access("read"))
        with self.assertRaises(AccessError):
            self.env.ref("gs25_date_check.action_gs25_date_check_expiry_report").with_user(self.warehouse).run()
        with self.assertRaises(AccessError):
            evidence.with_user(self.warehouse)._can_return_content("raw")
        with self.assertRaises(AccessError):
            evidence.with_user(self.manager).generate_access_token()
        self.assertEqual(record.sudo().create_uid, self.warehouse)
        self.assertTrue(record.with_user(self.manager).has_access("read"))
        self.assertEqual(evidence.with_user(self.manager).raw, b"Evidence fixture")
