from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged("post_install", "-at_install")
class TestGS25ExpiryWarning(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company, cls.other_company = cls.env["res.company"].create([{"name": "Date Check cảnh báo NVT"},
                                                                       {"name": "Date Check công ty khác"}])
        cls.env = cls.env(context={"allowed_company_ids": cls.company.ids, "tracking_disable": True})
        Warehouse = cls.env["stock.warehouse"]
        cls.nvt, cls.dw = Warehouse.create([
            {"name": "Date Check NVT", "code": "NVT", "company_id": cls.company.id},
            {"name": "Date Check DW", "code": "DW", "company_id": cls.company.id},
        ])
        if "gs25_store_warehouse_id" in cls.company._fields:
            cls.company.write({"gs25_store_warehouse_id": cls.nvt.id, "gs25_central_warehouse_id": cls.dw.id})
        cls.sale = cls._location("Kệ bán thử nghiệm", cls.nvt.lot_stock_id)
        quarantine_root = cls._location("Cách ly thử nghiệm", cls.nvt.view_location_id, usage="view")
        cls.quarantine = cls._location("Hàng không đạt", quarantine_root)
        if "gs25.receiving.quarantine.config" in cls.env:
            verify = cls._location("Hàng chờ xác minh", quarantine_root)
            cls.env["gs25.receiving.quarantine.config"].create({
                "company_id": cls.company.id, "root_id": quarantine_root.id,
                "rejected_id": cls.quarantine.id, "verification_id": verify.id,
            })
        cls.manager = cls._user("dc_expiry_manager", "gs25_date_check.group_gs25_date_check_manager", cls.company)
        cls.staff = cls._user("dc_expiry_staff", "gs25_date_check.group_gs25_date_check_user", cls.company)
        dw_group = "gs25_receiving.group_receiving_warehouse" if "gs25.receiving.exception" in cls.env else "stock.group_stock_user"
        cls.dw_user = cls._user("dc_expiry_dw", dw_group, cls.company)
        cls.admin = cls._user("dc_expiry_admin", "base.group_system,stock.group_stock_manager", cls.company)
        cls.foreign = cls._user("dc_expiry_foreign", "gs25_date_check.group_gs25_date_check_manager", cls.other_company)
        cls.product = cls.env["product.product"].create({
            "name": "Sản phẩm fixture HSD", "tracking": "lot", "is_storable": True, "use_expiration_date": True,
            "company_id": cls.company.id, "responsible_id": cls.admin.id,
        })

    @classmethod
    def _location(cls, name, parent, usage="internal"):
        return cls.env["stock.location"].create({"name": name, "location_id": parent.id,
                                                 "usage": usage, "company_id": cls.company.id})

    @classmethod
    def _user(cls, login, group, company):
        return new_test_user(cls.env, login=login, groups=group, company_id=company.id,
                             company_ids=[Command.set(company.ids)], notification_type="inbox", tz="Asia/Ho_Chi_Minh")

    def _lot(self, name, expiration, location=None, quantity=3):
        lot = self.env["stock.lot"].create({
            "name": name, "product_id": self.product.id, "company_id": self.company.id, "expiration_date": expiration,
        })
        if location:
            self._stock(lot, location, quantity)
        return lot

    def _stock(self, lot, location, quantity):
        self.env["stock.quant"]._update_available_quantity(self.product, location, quantity, lot_id=lot)

    def _run_cron(self):
        cron = self.env.ref("gs25_date_check.ir_cron_gs25_expiry_warning")
        cron.ir_actions_server_id.with_user(cron.user_id).run()

    def _notices(self, lots):
        return self.env["mail.message"].search([
            ("model", "=", "stock.lot"), ("res_id", "in", lots.ids),
            ("message_type", "=", "user_notification"), ("subject", "like", "GS25 - %"),
        ])

    def test_cron_notifies_store_manager_and_staff_for_sale_stock(self):
        now = fields.Datetime.now()
        near = self._lot("Cận hạn", now + timedelta(hours=18), self.sale)
        expired = self._lot("Hết hạn", now - timedelta(minutes=5), self.nvt.lot_stock_id)
        empty = self._lot("Hết tồn", now - timedelta(days=1), self.sale)
        self._stock(empty, self.sale, -3)
        other = self._lot("Kho khác", now - timedelta(days=1), self.dw.lot_stock_id)
        quarantine = self._lot("Cách ly", now - timedelta(days=1), self.quarantine)
        normal = self._lot("Còn hạn", now + timedelta(days=4), self.sale)
        self._stock(near, self.quarantine, 10)
        lots = near | expired | empty | other | quarantine | normal
        self._run_cron()
        self._run_cron()
        messages = self._notices(lots)
        self.assertEqual(len(messages), 2)
        self.assertEqual(set(messages.mapped("res_id")), {near.id, expired.id})
        self.assertEqual(messages.partner_ids, (self.manager | self.staff).partner_id)
        self.assertEqual(messages.author_id, self.env.ref("base.partner_root"))
        self.assertEqual(set(messages.mapped("subject")), {"GS25 - Cận hạn - Cận hạn", "GS25 - Hết hạn - Hết hạn"})
        self.assertFalse(self.manager.has_group("stock.group_stock_manager"))
        self.assertFalse(self.manager.has_group("stock.group_stock_user"))
        for outsider in self.dw_user | self.admin | self.foreign:
            self.assertNotIn(outsider.partner_id, messages.partner_ids)
        form = self.env.ref("gs25_date_check.view_gs25_expiry_warning_lot_form")
        for lot in near | expired:
            message = messages.filtered(lambda m: m.res_id == lot.id)
            self.assertIn(f'/odoo/stock.lot/{lot.id}?view_id={form.id}', message.body)
            self.assertIn("Tồn hiện có: 3", message.body)
            self.assertTrue(lot.with_user(self.manager).has_access("read"))
            self.assertEqual(lot.with_user(self.manager).read(["name"])[0]["name"], lot.name)
        inbox = self.env["mail.notification"].search([("mail_message_id", "in", messages.ids)])
        self.assertEqual(len(inbox), 4)
        self.assertEqual(set(inbox.mapped("notification_type")), {"inbox"})
        self.assertFalse(self.env["mail.activity"].search_count([("res_model", "=", "stock.lot"), ("res_id", "in", lots.ids)]))

    def test_same_expiration_notifies_each_stage_once(self):
        now = fields.Datetime.now()
        lot = self._lot("Cận hạn rồi hết hạn", now + timedelta(hours=5), self.sale)
        self._run_cron()
        with patch.object(fields.Datetime, "now", return_value=now + timedelta(hours=6)):
            lot.invalidate_recordset()
            self._run_cron()
            self._run_cron()
        self.assertEqual(len(self._notices(lot)), 2)

    def test_native_activities_use_product_responsible(self):
        now = fields.Datetime.now()
        lot = self._lot("Native expiry", now - timedelta(days=2), self.sale)
        with patch.object(fields.Date, "today", return_value=now.date()):
            lot._alert_date_exceeded()
        activity = self.env["mail.activity"].search([("res_model", "=", "stock.lot"), ("res_id", "=", lot.id)])
        self.assertEqual(activity.user_id, self.admin)
        self.assertTrue(lot.product_expiry_reminded)
        self.assertFalse(self._notices(lot))
