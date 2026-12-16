from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged("post_install", "-at_install")
class TestWeeklyInspection(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.staff = new_test_user(cls.env, login="dc_week_staff", groups="gs25_date_check.group_gs25_date_check_user")
        cls.other = new_test_user(cls.env, login="dc_week_other", groups="gs25_date_check.group_gs25_date_check_user")
        cls.manager = new_test_user(cls.env, login="dc_week_manager",
                                    groups="gs25_date_check.group_gs25_date_check_manager,stock.group_stock_user")
        wh = cls.env["stock.warehouse"].search([("code", "=", "NVT"), ("company_id", "=", cls.company.id)], limit=1)
        wh = wh or cls.env["stock.warehouse"].create({"name": "Kho W10 DC", "code": "NVT", "company_id": cls.company.id})
        cls.warehouse = wh
        if "gs25_store_warehouse_id" in cls.company._fields:
            cls.company.gs25_store_warehouse_id = wh
        cls.storage = wh.lot_stock_id
        cls.shelf = cls.env["stock.location"].create({
            "name": "Kệ fixture W10-DC", "usage": "internal", "location_id": cls.storage.id,
            "company_id": cls.company.id,
        })
        cls.product = cls.env["product.product"].create({
            "name": "Sản phẩm W10-DC", "default_code": "W10-DC-001", "barcode": "221000991",
            "tracking": "lot", "is_storable": True, "use_expiration_date": True,
        })
        cls.lot = cls.env["stock.lot"].create({
            "name": "W10 DC 01", "product_id": cls.product.id, "company_id": cls.company.id,
            "expiration_date": fields.Datetime.now() + timedelta(days=10),
        })
        cls.env["stock.quant"]._update_available_quantity(cls.product, cls.storage, 8, lot_id=cls.lot)
        cls.env["stock.quant"]._update_available_quantity(cls.product, cls.shelf, 2, lot_id=cls.lot)

    def _draft(self, note=False, quantity=0, proposal=False, lot=None):
        return self.env["gs25.date.check.record"].with_user(self.staff).create({
            "lot_id": (lot or self.lot).id, "quality_result": "good", "checked_quantity": quantity,
            "note": note, "proposed_action": proposal,
        })

    def _count(self, record, counts):
        record.action_gs25_take_snapshot()
        for line in record.current_inspection_line_ids:
            line.write({"counted_qty": counts.get(line.location_id.id, 0), "counted": True})

    def test_count_editor_opens_only_for_editable_snapshot_position(self):
        record = self._draft()
        record.action_gs25_take_snapshot()
        line = record.current_inspection_line_ids[0]
        action = line.action_gs25_open_count_editor()
        self.assertEqual((action["res_id"], action["target"]), (line.id, "new"))
        self.assertEqual(action["views"], [(self.env.ref("gs25_date_check.view_dc_inspection_line_count_form").id, "form")])
        for actor in (self.other, self.manager):
            with self.assertRaises(AccessError):
                line.with_user(actor).action_gs25_open_count_editor()
        line.write({"counted_qty": 0, "counted": True})
        self.assertTrue(line.counted)
        line._gs25_stamp_count()
        with self.assertRaises(AccessError):
            line.action_gs25_open_count_editor()

    def test_dashboard_period_buckets_and_calendar_keep_original_domains(self):
        records = self._draft() | self._draft()
        records.flush_recordset()
        for record, stamp in zip(records, ("2026-11-30 16:59:59", "2026-11-30 17:00:00")):
            self.env.cr.execute("""
                UPDATE gs25_date_check_record SET state = 'done', processed_date = %s, handling_action = 'monitor'
                WHERE id = %s
            """, (stamp, record.id))
        records.invalidate_recordset()
        dashboard = self.env["gs25.date.check.dashboard"].with_user(self.manager).with_context(
            tz="Asia/Ho_Chi_Minh",
        )
        data = dashboard.get_dashboard("results", "2026-11-30", "2026-12-01")
        trend = data["charts"][1]
        self.assertEqual(trend["type"], "line")
        self.assertEqual([(row["label"], row["value"]) for row in trend["rows"]], [("30/11", 1), ("01/12", 1)])
        for row, record in zip(trend["rows"], records):
            self.assertEqual(records.with_user(self.manager).search(row["action"]["domain"]), record)
        self.assertEqual(dashboard.get_dashboard("schedule")["links"][0]["views"][0][1], "calendar")
        technical = new_test_user(self.env, login="dc_dashboard_technical", groups="base.group_system,stock.group_stock_user")
        restricted = dashboard.with_user(technical).get_dashboard("schedule")
        self.assertFalse(restricted["charts"][0]["rows"])
        self.assertIn("chưa có quyền", restricted["scope"])
        self.assertFalse(any(link["res_model"] == "gs25.date.check.schedule" for link in restricted["links"]))
        with self.assertRaises(AccessError):
            dashboard.with_user(self.staff).get_dashboard("results")

    def test_snapshot_position_difference_and_recount_retains_code(self):
        record = self._draft(note="Lệch ba đơn vị giữa lưu trữ và kệ")
        record.action_gs25_take_snapshot()
        self.assertTrue(record.inspection_required)
        self.assertEqual(record.inspection_status, "pending")
        with self.assertRaises(ValidationError):
            record.action_submit()
        for line in record.current_inspection_line_ids:
            line.write({"counted_qty": 5 if line.location_id in (self.storage | self.shelf) else 0, "counted": True})
        self.assertEqual((record.snapshot_total, record.counted_total, record.inspection_status), (10, 10, "difference"))
        original = record.current_inspection_line_ids
        self.env["stock.quant"]._update_available_quantity(self.product, self.shelf, 2, lot_id=self.lot)
        self.assertEqual(record.snapshot_total, 10)
        record.action_submit()
        original_code = record.name
        with self.assertRaises(AccessError):
            original.write({"counted_qty": 0})
        manager = record.with_user(self.manager)
        manager.recount_reason = "Kiểm lại sau khi xác minh vị trí"
        manager.action_gs25_request_recount()
        self.assertEqual((record.state, record.name, record.inspection_revision, record.snapshot_total),
                         ("draft", original_code, 2, 12))
        self.assertTrue(all(original.mapped("counted_at")))
        self.assertFalse(any(record.current_inspection_line_ids.mapped("counted")))

    def test_schedule_normal_result_advances_without_creating_record(self):
        Schedule = self.env["gs25.date.check.schedule"].with_user(self.manager)
        Visit = self.env["gs25.date.check.visit"].with_user(self.staff)
        due = fields.Datetime.now() - timedelta(hours=2)
        scheduled = Schedule.create({
            "name": "Lịch fixture", "assignee_id": self.staff.id, "product_id": self.product.id,
            "next_due_at": due, "repeat_count": 1, "repeat_unit": "weeks",
        })
        before = self.env["gs25.date.check.record"].search_count([])
        self.assertFalse(scheduled.with_user(self.other).has_access("read"))
        self.env["gs25.date.check.schedule"]._gs25_cron_due()
        self.env["gs25.date.check.schedule"]._gs25_cron_due()
        messages = self.env["mail.message"].search([
            ("model", "=", scheduled._name), ("res_id", "=", scheduled.id),
            ("subject", "=", "GS25 - Lịch kiểm tra hạn sử dụng đến hạn"),
        ])
        self.assertEqual(len(messages), 1)
        self.assertIn(self.staff.partner_id, messages.partner_ids)
        self.assertNotIn(self.other.partner_id, messages.partner_ids)
        values = {"schedule_id": scheduled.id, "lot_id": self.lot.id, "expected_due_at": due,
                  "note": "Đã kiểm, tình trạng bình thường"}
        log = Visit.create(values)
        self.assertEqual((log.checked_by_id, log.due_at, scheduled.next_due_at),
                         (self.staff, due, due + timedelta(weeks=1)))
        Visit.create({"lot_id": self.lot.id, "note": "Kiểm ngoài lịch, bình thường"})
        with self.assertRaises(ValidationError):
            Visit.create(values)
        self.assertEqual(self.env["gs25.date.check.record"].search_count([]), before)

    def test_manager_decides_without_overwriting_proposal_and_staff_reports(self):
        record = self._draft(quantity=3, proposal="priority_sale")
        self._count(record, {self.storage.id: 8, self.shelf.id: 2})
        record.action_submit()
        decision = record.with_user(self.manager)
        review = fields.Datetime.now() + timedelta(days=1)
        with self.assertRaises(ValidationError):
            decision._gs25_decide("monitor", 4, review, False, 1)
        decision._gs25_decide("monitor", 4, review, "Theo dõi thay ưu tiên bán.", 1)
        approval = self.env["mail.message"].search([
            ("model", "=", record._name), ("res_id", "=", record.id),
            ("subject", "like", "Đã duyệt phương án"),
        ])
        self.assertEqual(approval.partner_ids, self.staff.partner_id)
        self.assertIn(f"/odoo/{record._name}/{record.id}", approval.body)
        self.assertEqual((record.proposed_action, record.checked_quantity, record.decision_action, record.decision_quantity),
                         ("priority_sale", 3, "monitor", 4))
        with self.assertRaises(AccessError):
            record.action_gs25_confirm_execution()
        record._gs25_report_execution(2, "Thực hiện một phần", 1)
        with self.assertRaises(ValidationError):
            decision.action_gs25_confirm_execution()
        record._gs25_report_execution(4, "Ghi nhận đủ để theo dõi", 1)
        decision.action_gs25_confirm_execution()
        self.assertEqual((record.state, record.processed_by_id, record.next_check_date), ("done", self.staff, review))
        self.assertEqual((record.inventory_posted_qty, record.lot_id.gs25_nvt_quantity), (0, 10))

    def test_count_discrepancy_links_native_internal_transfer(self):
        record = self._draft(note="Đã xác minh đổi vị trí", quantity=2, proposal="monitor")
        self._count(record, {self.storage.id: 5, self.shelf.id: 5})
        record.action_submit()
        decision = record.with_user(self.manager)
        with self.assertRaisesRegex(ValidationError, "không khớp"):
            decision._gs25_accept_reconciliation(self.env["stock.move"], "Chưa có chứng từ thực tế", 1)
        picking = self.env["stock.picking"].with_user(self.manager).create({
            "company_id": self.company.id, "picking_type_id": self.warehouse.int_type_id.id,
            "location_id": self.storage.id, "location_dest_id": self.shelf.id,
            "move_ids": [Command.create({
                "product_id": self.product.id, "product_uom": self.product.uom_id.id, "product_uom_qty": 3,
                "location_id": self.storage.id, "location_dest_id": self.shelf.id,
            })],
        })
        picking.action_confirm()
        picking.action_assign()
        self.assertEqual(picking.move_line_ids.lot_id, self.lot)
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True, skip_sms=True).button_validate()
        decision._gs25_accept_reconciliation(picking.move_ids, "Đổi vị trí 3 đơn vị", 1)
        self.assertTrue(record.reconciled_at)
        self.assertEqual(decision.reconciliation_move_ids, picking.move_ids)

    def test_expired_quarantine_from_two_locations_then_scrap(self):
        if "gs25.receiving.quarantine.config" not in self.env:
            self.skipTest("Cần mô hình cấu hình cách ly liên module.")
        config = self._quarantine_config()
        self.lot.expiration_date = fields.Datetime.now() - timedelta(days=1)
        record = self._draft(note="Hết hạn, tách riêng", quantity=10, proposal="remove")
        self._count(record, {self.storage.id: 8, self.shelf.id: 2})
        for line in record.current_inspection_line_ids.filtered("counted_qty"):
            line.hold_input_qty = line.counted_qty
        record._gs25_report_quarantine("rejected", "Chuyển hết lô ra khỏi tồn bán", 1)
        record.action_submit()
        manager = record.with_user(self.manager)
        manager.action_gs25_post_quarantine()
        self.assertEqual((record.quarantine_physical_qty, record.quarantine_posted_qty), (10, 10))
        self.assertEqual(len(manager.quarantine_picking_ids), 2)
        with self.assertRaises(ValidationError):
            manager.action_gs25_post_quarantine()
        manager._gs25_decide("remove", 10, False, False, 1)
        record._gs25_report_execution(10, "Đã thực hiện loại bỏ thực tế", 1)
        manager.action_gs25_confirm_execution()
        self.assertEqual((record.state, record.inventory_posted_qty, record.remaining_action_qty), ("done", 10, 0))
        self.assertEqual(manager.scrap_ids.location_id, config.rejected_id)
        self.assertEqual(manager.scrap_ids.lot_id, self.lot)
        self.assertEqual(manager.scrap_ids.state, "done")
        with self.assertRaises(ValidationError):
            manager.action_gs25_confirm_execution()

    def _quarantine_config(self):
        Config = self.env["gs25.receiving.quarantine.config"]
        config = Config.search([("company_id", "=", self.company.id)], limit=1)
        if config:
            return config
        Location = self.env["stock.location"]
        root = Location.create({"name": "Cách ly DC", "location_id": self.warehouse.view_location_id.id,
                                "usage": "view", "company_id": self.company.id})
        rejected, verify = Location.create([
            {"name": name, "location_id": root.id, "usage": "internal", "company_id": self.company.id}
            for name in ("Hàng không đạt", "Hàng chờ xác minh")
        ])
        return Config.create({"company_id": self.company.id, "root_id": root.id,
                              "rejected_id": rejected.id, "verification_id": verify.id})

    def test_quarantine_preserves_existing_reservation(self):
        if "gs25.receiving.quarantine.config" not in self.env:
            self.skipTest("Cần mô hình cấu hình cách ly liên module.")
        self._quarantine_config()
        picking = self.env["stock.picking"].with_user(self.manager).create({
            "company_id": self.company.id, "picking_type_id": self.warehouse.int_type_id.id,
            "location_id": self.storage.id, "location_dest_id": self.shelf.id,
            "move_ids": [Command.create({
                "product_id": self.product.id, "product_uom": self.product.uom_id.id, "product_uom_qty": 3,
                "location_id": self.storage.id, "location_dest_id": self.shelf.id,
            })],
        })
        picking.action_confirm()
        picking.action_assign()
        self.assertEqual((picking.move_line_ids.lot_id, picking.move_line_ids.quantity), (self.lot, 3))

        record = self._draft(note="Tách lượng ở khu lưu trữ", quantity=8, proposal="remove")
        self._count(record, {self.storage.id: 8, self.shelf.id: 2})
        record.current_inspection_line_ids.filtered(lambda row: row.location_id == self.storage).hold_input_qty = 8
        record._gs25_report_quarantine("verify", "Giữ tại khu lưu trữ để xác minh", 1)
        record.action_submit()
        manager = record.with_user(self.manager)
        manager.action_gs25_post_quarantine()
        self.assertEqual((record.quarantine_posted_qty, record.quarantine_unposted_qty), (5, 3))
        self.assertEqual((picking.state, picking.move_line_ids.quantity), ("assigned", 3))
        with self.assertRaises(ValidationError):
            manager.action_gs25_post_quarantine()

    def test_core_excludes_only_shelf_hold_before_and_after_posting(self):
        if "gs25.receiving.quarantine.config" not in self.env:
            self.skipTest("Cần cấu hình cách ly liên module.")
        config = self._quarantine_config()
        record = self._draft(note="Tách hai đơn vị tại kệ", quantity=2, proposal="remove")
        self._count(record, {self.storage.id: 8, self.shelf.id: 2})
        record.current_inspection_line_ids.filtered(lambda row: row.location_id == self.shelf).hold_input_qty = 2
        record._gs25_report_quarantine("verify", "Giữ hàng cần xác minh tại kệ", 1)
        record.action_submit()
        manager = record.with_user(self.manager)
        manager._gs25_decide("remove", 2, False, False, 1)
        result = self.warehouse._gs25_qualified_stock(self.product)[self.product.id]
        self.assertEqual((result["physical"], result["eligible"], result["available"]), (10, 8, 8))
        self.assertEqual([(row.location_id, qty) for row, qty, _free in result["rows"]], [(self.storage, 8)])
        manager.action_gs25_post_quarantine()
        result = self.warehouse._gs25_qualified_stock(self.product)[self.product.id]
        self.assertEqual((result["physical"], result["eligible"], result["available"]), (8, 8, 8))
        self.assertEqual(self.lot.gs25_dc_quarantine_qty, 2)
        report = self.env["gs25.receiving.report.quarantine"].search([
            ("lot_id", "=", self.lot.id), ("location_id", "=", config.verification_id.id),
        ])
        self.assertEqual(report.quantity, 2)
        self.assertIn(record.name, report.dc_sources)
