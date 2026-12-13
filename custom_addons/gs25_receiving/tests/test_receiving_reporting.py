from ast import literal_eval
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from .test_receiving_shelf import ShelfFixture


@tagged("post_install", "-at_install")
class TestReceivingReporting(ShelfFixture, TransactionCase):
    def _report(self, kind, actor=None):
        self.env.flush_all()
        return self.env["gs25.receiving.report." + kind].with_user(actor or self.manager)

    def _policy(self, **values):
        return self.env["gs25.receiving.resolution.policy"].create(dict(values, company_id=self.company.id))

    def _forward_shortage(self, receipt):
        case = self._exceptions(receipt, "sl")
        self.env["ir.sequence"].create({
            "name": "SL RC6 fixture", "company_id": self.company.id,
            "code": "gs25.receiving.sl", "prefix": "SL-RC6-%s-" % self.company.id,
        })
        case.line_ids.write({"reason": "Biên bản đối soát RC6"})
        self._attach_count_video(case.picking_id)
        case.action_submit()
        case.with_user(self.manager).action_confirm()
        case.with_user(self.manager).action_forward()
        return case

    def _notifications(self, subject, **filters):
        return self.env["mail.message"].search([
            ("subject", "=", subject), *((key, "=", value) for key, value in filters.items()),
        ])

    def test_rc7_central_validate_and_read_only_linked_supply(self):
        delivery, receipt, _ = self._chain([(10, None)], dispatch_now=False)
        proposal = delivery.gs25_proposal_id
        receiving = receipt.with_user(self.employee)
        central_group = self.env.ref("gs25_replenishment.group_gs25_replenishment_central")
        stock_group = self.env.ref("stock.group_stock_user")
        manager_group = self.env.ref("gs25_replenishment.group_gs25_replenishment_manager")
        central, inventory, mixed_manager = self.env["res.users"].create([{
            "name": "RC7 stock " + key, "login": "rc7_stock_" + key, "company_id": self.company.id,
            "company_ids": [Command.set(self.company.ids)], "group_ids": [Command.set(group.ids)],
        } for key, group in (("central", central_group), ("inventory", stock_group), ("mixed", manager_group | stock_group))])
        self.assertTrue(central.has_group("stock.group_stock_user"))
        self.assertTrue(mixed_manager.has_group("stock.group_stock_user"))
        self.assertFalse(self.employee.has_group("stock.group_stock_user"))
        self.assertEqual(receiving.action_gs25_open_dx()["res_id"], proposal.id)
        self.assertEqual(proposal.line_ids.with_user(self.employee).read(["approved_qty"])[0]["approved_qty"], 10)
        with self.assertRaises(AccessError):
            proposal.with_user(self.employee).write({"manager_note": "Không hợp lệ"})
        with self.assertRaises(AccessError):
            delivery.with_user(inventory).write({"gs25_proposal_id": False})
        with self.assertRaises(AccessError):
            delivery.with_user(inventory).action_assign()
        with self.assertRaises(AccessError):
            delivery.with_user(inventory).action_confirm()
        for actor in (inventory, mixed_manager, self.warehouse_user):
            with self.assertRaises(AccessError):
                delivery.with_user(actor).button_validate()
        dispatch = delivery.with_user(central)
        self._handover_dispatch(dispatch)
        self.assertEqual(dispatch.state, "done")
        self.assertFalse(proposal.with_user(self.warehouse_user).has_access("read"))
        receipt = self._start(receipt)
        self._count(receipt, 8)
        receipt.action_gs25_confirm_count()
        case = self._forward_shortage(receipt)
        self.assertTrue(case.with_user(self.warehouse_user).has_access("read"))
        self.assertEqual(receipt.with_user(self.warehouse_user).action_gs25_open_dx()["res_id"], proposal.id)
        self.assertTrue(delivery.with_user(self.warehouse_user).has_access("read"))
        with self.assertRaises(AccessError):
            receipt.with_user(self.warehouse_user).action_gs25_prepare_quality()

    def test_rc7_qc_month_respects_vietnam_boundary(self):
        receipts = [self._prepared(10, 10, 7, 3)[1] for _ in range(2)]
        for receipt, stamp in zip(receipts, ("2026-01-31 16:59:59", "2026-01-31 17:00:00")):
            quality = receipt._gs25_current_quality()
            quality.flush_recordset()
            self.env.cr.execute("UPDATE gs25_receiving_quality_line SET checked_at = %s WHERE id = %s",
                                (stamp, quality.id))
            quality.invalidate_recordset(["checked_at"])
        report = self._report("quality.rate")
        domain = [("product_id", "=", self.product.id)]
        rows = report.search(domain, order="month")
        self.assertEqual([str(month) for month in rows.mapped("month")], ["2026-01-01", "2026-02-01"])
        self.assertEqual(report.with_context(tz="UTC").search(domain, order="month").mapped("inspected_qty"), [10, 10])
        dashboard = self.env["gs25.receiving.dashboard"].with_user(self.manager).with_context(tz="Asia/Ho_Chi_Minh")
        january = dashboard.get_dashboard("quality", "2026-01-31", "2026-01-31")
        self.assertIn("trọn tháng 01/2026", january["scope"])
        self.assertEqual(january["cards"][0]["value"], 1)
        self.assertEqual(january["charts"][1]["axis"], "percent")
        self.assertEqual([chart_row["value"] for chart_row in january["charts"][1]["rows"]], [70])
        self.assertEqual(report.search(january["links"][0]["domain"]), rows[0])
        no_daily_qc = dashboard.get_dashboard("quality", "2026-01-30", "2026-01-30")
        self.assertTrue(no_daily_qc["empty"])
        self.assertIn("Tỷ lệ bên dưới", no_daily_qc["empty_message"])
        self.assertEqual(len(no_daily_qc["charts"][1]["rows"]), 1)

    def test_rc6_a_overview_counts_receipts_and_distinguishes_shortage_from_qc(self):
        _, receipt, _ = self._prepared(30, 25, 22, 3)
        _, qc_only, _ = self._prepared(10, 10, 5, 5)
        Report = self._report("receipt")
        domain = [("picking_id", "in", [receipt.id, qc_only.id]), ("warehouse_id", "=", self.nvt.id),
                  ("company_id", "=", self.company.id), ("receiving_state", "=", "ready"),
                  ("scheduled_date", ">=", fields.Datetime.subtract(fields.Datetime.now(), days=1))]
        reports = Report.search(domain)
        self.assertEqual(set(reports.ids), {receipt.id, qc_only.id})
        self.assertEqual(Report._read_group(domain, [], ["receipt_count:sum", "sl_count:sum", "kd_count:sum"]),
                         [(2, 1, 2)])
        row = reports.browse(receipt.id)
        self.assertEqual((row.dx_name, row.received_by, row.count_state, row.quality_state),
                         (receipt.sudo().gs25_proposal_id.name, self.employee, "confirmed", "confirmed"))
        counts = self._report("count").search([("picking_id", "in", reports.ids)], order="id")
        self.assertEqual([(count.shipped_qty, count.counted_qty, count.shortage_qty) for count in counts],
                         [(30, 25, 5), (10, 10, 0)])
        action = self.env.ref("gs25_receiving.action_report_receipt")
        self.assertEqual([view_type for _, view_type in action.views], ["list", "pivot", "graph"])
        for view_id, view_type in action.views:
            self.assertTrue(Report.get_view(view_id, view_type)["arch"])

    def test_rc6_b_count_revision_keeps_history_out_of_current_results(self):
        _, receipt, _ = self._prepared(10, 7, 7, 0)
        current = [("picking_id", "=", receipt.id), ("is_current", "=", True)]
        self.assertEqual(self._report("count").search(current).shortage_qty, 3)
        receipt.with_user(self.manager)._gs25_reopen_receiving("recount", "Kiểm tra lại RC6")
        self.assertFalse(self._report("count").search(current))
        self._count(receipt, 9)
        receipt.action_gs25_confirm_count()
        current_report = self._report("count").search(current)
        all_reports = self._report("count").search([("picking_id", "=", receipt.id)], order="revision")
        self.assertEqual(all_reports.mapped("shortage_qty"), [3, 1])
        self.assertEqual(current_report, all_reports[-1])
        self.assertEqual(current_report.case_revision, current_report.case_id.revision)
        self.assertFalse(self._report("quality").search(current))

    def test_rc6_c_qc_reason_and_weighted_rate_by_product_and_unit(self):
        _, receipt, _ = self._chain([(4, self.lots[0]), (6, self.lots[0])], product=self.tracked)
        receipt = self._start(receipt)
        lines = receipt._gs25_current_count()
        for count in lines:
            count.write({"counted_qty": count.shipped_qty, "is_counted": True})
        receipt.action_gs25_confirm_count()
        receipt.action_gs25_prepare_quality()
        quality = receipt._gs25_current_quality()
        reasons = self.env.ref("gs25_receiving.quality_reason_condition") | self.env.ref("gs25_receiving.quality_reason_packaging")
        for line in quality:
            rejected = 2 if line == quality[0] else 0
            values = self._qc_values(line.counted_qty - rejected, rejected, "match")
            if rejected:
                values["reason_ids"] = [Command.set(reasons.ids)]
            line.write(values)
        receipt.action_gs25_confirm_quality()
        _, other_receipt, _ = self._prepared(30, 30, 15, 15, self.tracked, self.lots[0], "match")
        kg = self.env.ref("uom.product_uom_kgm")
        weighed = self.env["product.product"].create({"name": "Hàng cân RC6", "uom_id": kg.id, "is_storable": True})
        self._prepared(5, 5, 5, 0, weighed)
        detail = self._report("quality").search([("picking_id", "in", [receipt.id, other_receipt.id])])
        self.assertEqual(sum(detail.mapped("inspected_qty")), 40)
        self.assertEqual(sum(detail.mapped("rejected_qty")), 17)
        self.assertEqual(detail.mapped("reason_ids"), reasons)
        self.assertIn(2, [len(row.reason_ids) for row in detail])
        rates = self._report("quality.rate").search([("product_id", "in", (self.tracked | weighed).ids)])
        self.assertEqual(len(rates), 2)
        self.assertEqual(rates.filtered(lambda row: row.uom_id == kg).acceptance_rate, 100)
        self.assertEqual(rates.filtered(lambda row: row.product_id == self.tracked).acceptance_rate, 57.5)
        with self.assertRaises(UserError):
            rates._read_group([], [], ["acceptance_rate:avg"])
        with self.assertRaises(UserError):
            detail._read_group([], [], ["inspected_qty:sum"])

    def test_quality_rate_excludes_legacy_line_without_sample(self):
        _, current, _ = self._prepared(10, 10, 8, 2)
        _, legacy, _ = self._prepared(15, 15, 15, 0)
        legacy_quality = legacy._gs25_current_quality()
        self.env.flush_all()
        # A legacy row can have accepted quantity without a recorded rejected quantity.
        self.env.cr.execute("UPDATE gs25_receiving_quality_line SET rejected_qty = NULL WHERE id = %s",
                            (legacy_quality.id,))
        reports = self._report("quality").search([("picking_id", "in", (current | legacy).ids)])
        self.assertEqual(reports.filtered(lambda row: row.picking_id == legacy).accepted_qty, 15)
        rates = self._report("quality.rate").search([("product_id", "=", self.product.id)])
        self.assertEqual((rates.inspected_qty, rates.accepted_qty, rates.acceptance_rate), (10, 8, 80))
        dashboard = self.env["gs25.receiving.dashboard"].with_user(self.manager).get_dashboard("quality")
        warning = next(card for card in dashboard["cards"] if card["label"] == "Dòng lịch sử thiếu lượng kiểm tra")
        self.assertEqual(warning["value"], 1)
        self.assertEqual([row["value"] for row in dashboard["charts"][1]["rows"]], [80])
        self.assertEqual(self._report("quality").search(warning["action"]["domain"]).picking_id, legacy)

    def test_rc6_d_exception_progress_and_overdue_flags(self):
        self._policy(response_minutes=60, resolution_minutes=120)
        _, receipt, _ = self._prepared(30, 25, 25, 0)
        case = self._forward_shortage(receipt)
        domain = [("case_id", "=", case.id)]
        row = self._report("exception").search(domain)
        self.assertEqual((row.state, row.overdue, row.executed_qty, row.remaining_qty), ("sent_dw", False, 0, 5))
        case._gs25_update({"response_due_at": fields.Datetime.subtract(fields.Datetime.now(), hours=1)})
        self.env.flush_all()
        row.invalidate_recordset()
        self.assertTrue(row.overdue)
        self.assertEqual(row.state, "sent_dw")
        dashboard = self.env["gs25.receiving.dashboard"].with_user(self.manager).get_dashboard("exceptions")
        overdue = dashboard["tables"][0]["rows"]
        self.assertEqual([entry["label"] for entry in overdue], [case.display_name])
        self.assertEqual(self._report("exception").search(overdue[0]["action"]["domain"]).case_id, case)
        case._gs25_update({"state": "closed"})
        self.env.flush_all()
        row.invalidate_recordset()
        self.assertFalse(row.overdue)
        self.assertFalse(row.documents)

    def test_rc6_i_pending_quality_does_not_create_shortage_or_quarantine_stock(self):
        config = self._layout()
        _, receipt, _ = self._prepared(5, 5, 0, 5, self.tracked, self.lots[0], "pending", "Chưa xác minh mã lô")
        domain = [("picking_id", "=", receipt.id), ("is_current", "=", True)]
        qc = self._report("quality").search(domain)
        self.assertEqual((qc.inspected_qty, qc.accepted_qty, qc.rejected_qty, qc.pending_qty), (5, 0, 0, 5))
        self.assertEqual(self._report("count").search(domain).shortage_qty, 0)
        self._isolate(receipt, 5)
        exception = self._report("exception").search([("case_id", "=", qc.case_id.id)])
        self.assertEqual((exception.isolated_qty, exception.posted_isolation_qty, exception.remaining_qty), (5, 0, 5))
        self.assertFalse(self._report("quarantine").search([("location_id", "=", config.verification_id.id)]))

    def test_rc6_e_quarantine_uses_native_balances_without_repeating_lot(self):
        config = self._layout()
        cases = self.env["gs25.receiving.exception"]
        for quantity in (3, 2):
            _, receipt, _ = self._prepared(quantity, quantity, 0, quantity, self.tracked, self.lots[0], "match")
            self._isolate(receipt, quantity)
            receipt.action_gs25_finalize_receipt()
            cases |= self._exceptions(receipt.sudo(), "kd")
        reports = self._report("quarantine").search([("location_id", "=", config.rejected_id.id)])
        self.assertEqual(len(reports), 1)
        self.assertEqual((reports.quantity, reports.reserved_qty), self._quant(config.rejected_id, self.tracked, self.lots[0]))
        self.assertEqual((reports.quantity, reports.available_qty, reports.lot_id), (5, 5, self.lots[0]))
        self.assertEqual(reports.expiration, self.lots[0].expiration_date)
        self.assertTrue(reports.isolation_at)
        for case in cases:
            self.assertIn(case.display_name, reports.cases)
            self.assertIn(case.display_name, reports.obligations)
        self.assertEqual(self._quant(self.nvt.lot_stock_id, self.tracked, self.lots[0]), (0, 0))

    def test_rc6_f_access_action_export_and_pivot(self):
        _, receipt, _ = self._prepared(10, 10, 10, 0)
        menu = self.env.ref("gs25_receiving.menu_receiving_reports")
        (self.manager | self.employee | self.warehouse_user).write({
            "group_ids": [Command.link(self.env.ref("base.group_allow_export").id)],
        })
        self.assertIn(menu.id, menu.with_user(self.manager)._visible_menu_ids())
        action = self.env.ref("gs25_receiving.action_report_receipt")
        row = self._report("receipt").browse(receipt.id)
        self.assertEqual(row.export_data(["dx_name"])["datas"], [[row.dx_name]])
        outside_company = self.env["res.company"].create({"name": "RC6 ngoài công ty"})
        outside = self.env["res.users"].create({
            "name": "Quản lý ngoài công ty RC6", "login": "rc6_manager_outside", "company_id": outside_company.id,
            "company_ids": [Command.set(outside_company.ids)], "group_ids": [Command.set(self.manager.group_ids.ids)],
        })
        admin_only = self.env["res.users"].create({
            "name": "Quản trị kỹ thuật RC6", "login": "rc6_technical_only", "company_id": self.company.id,
            "company_ids": [Command.set(self.company.ids)], "group_ids": [Command.link(self.env.ref("base.group_system").id)],
        })
        self.assertIn(menu.id, menu.with_user(admin_only)._visible_menu_ids())
        self.assertEqual(row.with_user(admin_only).read(["dx_name"])[0]["dx_name"], row.dx_name)
        self.assertFalse(row.with_user(admin_only).has_access("write"))
        shelf = self.env["gs25.receiving.dashboard"].with_user(admin_only).get_dashboard("shelf")
        self.assertFalse(shelf["charts"][0]["rows"])
        self.assertFalse(shelf["links"])
        self.assertIn("chưa có quyền", shelf["scope"])
        for actor in (self.employee, self.warehouse_user):
            self.assertNotIn(menu.id, menu.with_user(actor)._visible_menu_ids())
            # A window action identifier can be known. Model rights still apply on every data entry point.
            with self.assertRaises(AccessError):
                self.env[action.res_model].with_user(actor).search([])
            with self.assertRaises(AccessError):
                row.with_user(actor).export_data(["dx_name"])
            with self.assertRaises(AccessError):
                row.with_user(actor)._read_group([], [], ["receipt_count:sum"])
        out = row.with_user(outside).with_context(allowed_company_ids=outside_company.ids)
        self.assertFalse(out.search([("id", "=", row.id)]))
        self.assertEqual(out._read_group([], [], ["receipt_count:sum"]), [(0,)])
        with self.assertRaises(AccessError):
            out.read(["dx_name"])
        for kind in ("count", "quality", "quality.rate", "exception", "quarantine"):
            with self.assertRaises(AccessError):
                self._report(kind, self.warehouse_user).search([])
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            row.write({"dx_name": "Sửa từ báo cáo"})

    def test_rc6_g_cron_sla_scoped_idempotent_and_rollback(self):
        self._policy(response_minutes=60, resolution_minutes=120, sla_reminder_lead_minutes=10)
        _, receipt, _ = self._prepared(30, 25, 25, 0)
        case = self._forward_shortage(receipt)
        cron = self.env["gs25.receiving.reminder"]
        for kind, interval in (("sla", "hours"), ("quarantine", "days"), ("shelf", "hours")):
            record = self.env.ref("gs25_receiving.cron_receiving_" + kind)
            self.assertFalse(record.active)
            self.assertEqual((record.interval_number, record.interval_type), (1, interval))
        cron._cron_gs25_sla()
        subject = "GS25 - Quá hạn phản hồi kho tổng"
        soon = "GS25 - Đến hạn phản hồi kho tổng"
        self.assertFalse(self._notifications(soon, res_id=case.id))
        with patch.object(fields.Datetime, "now", return_value=case.response_due_at - timedelta(minutes=5)):
            cron._cron_gs25_sla()
            cron._cron_gs25_sla()
        self.assertEqual(self._notifications(soon, res_id=case.id).partner_ids, self.warehouse_user.partner_id)
        self.assertEqual(len(self._notifications(soon, res_id=case.id)), 1)
        with patch.object(fields.Datetime, "now", return_value=case.response_due_at + timedelta(minutes=1)):
            with self.assertRaisesRegex(RuntimeError, "rollback fixture"), self.env.cr.savepoint():
                cron._cron_gs25_sla()
                self.assertEqual(len(self._notifications(subject, res_id=case.id)), 1)
                raise RuntimeError("rollback fixture")
            self.assertFalse(self._notifications(subject, res_id=case.id))
            cron._cron_gs25_sla()
            cron._cron_gs25_sla()
        message = self._notifications(subject, res_id=case.id)
        self.assertEqual(len(message), 1)
        self.assertEqual(message.partner_ids, self.warehouse_user.partner_id)
        self.assertEqual(message.author_id, self.env.ref("base.partner_root"))
        self.assertIn(f"/{case.id}", message.body)
        self.assertIn(case.name, message.body)
        self.assertEqual(case.state, "sent_dw")
        with self.assertRaisesRegex(RuntimeError, "rollback fixture"), self.env.cr.savepoint():
            with patch.object(fields.Datetime, "now", return_value=case.resolution_due_at + timedelta(minutes=1)):
                cron._cron_gs25_sla()
            resolution = self._notifications("GS25 - Quá hạn xử lý ngoại lệ", res_id=case.id)
            self.assertEqual(resolution.partner_ids, self.manager.partner_id)
            raise RuntimeError("rollback fixture")
        case._gs25_update({"state": "closed"})
        with patch.object(fields.Datetime, "now", return_value=case.resolution_due_at + timedelta(minutes=1)):
            cron._cron_gs25_sla()
        self.assertFalse(self._notifications("GS25 - Quá hạn xử lý ngoại lệ", res_id=case.id))

    def test_rc6_h_cron_quarantine_shelf_do_not_post_stock(self):
        self._policy(quarantine_reminder_minutes=10)
        config = self._layout()
        _, receipt, _ = self._prepared(5, 5, 0, 5)
        self._isolate(receipt, 5)
        receipt.action_gs25_finalize_receipt()
        case = self._exceptions(receipt, "kd")
        layout = self._shelf_layout()
        rule = self._shelf_rule(layout)
        self._put(layout.storage_id, 7)
        self.assertEqual(rule.transfer_qty, 7)
        self.assertEqual(rule.need_qty, rule.sudo()._gs25_shelf_snapshot()["need"])
        need = self.env.ref("gs25_receiving.menu_report_shelf_need").action
        history = self.env.ref("gs25_receiving.menu_report_shelf_history").action
        self.assertEqual((need.view_mode, history.view_mode), ("list,form", "list"))
        self.assertEqual(dict((mode, view_id) for view_id, mode in need.views)["form"],
                         self.env.ref("gs25_receiving.view_shelf_need_report_form").id)
        self.assertEqual(need.view_id, self.env.ref("gs25_receiving.view_shelf_need_list"))
        self.assertEqual(history.view_id, self.env.ref("gs25_receiving.view_shelf_picking_list"))
        self.assertIn(("state", "=", "done"), literal_eval(history.domain))
        Picking = self.env["stock.picking"]
        domain = [("company_id", "=", self.company.id)]
        before = [(p.id, p.state) for p in Picking.search(domain, order="id")]
        cron = self.env["gs25.receiving.reminder"]
        cron._cron_gs25_quarantine()
        subject = "GS25 - Tồn cách ly cần xử lý"
        action = self.env.ref("gs25_receiving.action_report_quarantine")
        quarantine_date = self._report("quarantine").search([("location_id", "=", config.rejected_id.id)]).isolation_at
        with patch.object(fields.Datetime, "now", return_value=quarantine_date + timedelta(minutes=11)):
            for _ in range(2):
                cron._cron_gs25_quarantine()
                cron._cron_gs25_shelf()
        quarantine = self._notifications(subject).filtered(lambda mail: case.display_name in mail.body)
        shelf = self._notifications("GS25 - Kệ cần bổ sung", model=rule._name, res_id=rule.id)
        self.assertEqual((len(quarantine), len(shelf)), (1, 1))
        self.assertIn(f"/odoo/action-{action.id}", quarantine.body)
        self.assertIn(f"/{rule.id}", shelf.body)
        self.assertEqual(quarantine.partner_ids | shelf.partner_ids, self.manager.partner_id)
        self.assertEqual([(p.id, p.state) for p in Picking.search(domain, order="id")], before)
        self.assertEqual(self._quant(config.rejected_id), (5, 0))
        self.assertEqual(self._quant(layout.shelf_id), (0, 0))
        self._put(layout.shelf_id, 10)
        cron._cron_gs25_shelf()
        self._put(layout.shelf_id, -10)
        cron._cron_gs25_shelf()
        self.assertEqual(len(self._notifications("GS25 - Kệ cần bổ sung", model=rule._name, res_id=rule.id)), 2)
