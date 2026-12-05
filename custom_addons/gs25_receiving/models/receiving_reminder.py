from markupsafe import Markup

from odoo import api, fields, models

from .receipt_stock import _lock_stock_records


class ReceivingResolutionPolicy(models.Model):
    _inherit = "gs25.receiving.resolution.policy"

    sla_reminder_lead_minutes = fields.Integer(string="Nhắc trước hạn SLA (phút, 0 = chỉ nhắc đến hoặc quá hạn)")
    quarantine_reminder_minutes = fields.Integer(string="Nhắc tồn cách ly sau (phút, 0 = tắt)")

    _nonnegative_reminder_minutes = models.Constraint(
        "CHECK(sla_reminder_lead_minutes >= 0 AND quarantine_reminder_minutes >= 0)",
        "Thời gian nhắc việc không được âm.",
    )


class ReceivingReminder(models.Model):
    _name = "gs25.receiving.reminder"
    _description = "Dấu vết gửi nhắc việc GS25"
    _log_access = False

    key = fields.Char(required=True)
    signature = fields.Char(required=True)
    _unique_key = models.Constraint("UNIQUE(key)", "Mỗi nguồn nhắc việc chỉ có một dấu vết hiện hành.")

    @api.model
    def _gs25_claim(self, key, signature):
        # The claim and the message are committed or rolled back together.
        self.env.cr.execute("""
            INSERT INTO gs25_receiving_reminder (key, signature)
            VALUES (%s, %s)
            ON CONFLICT (key) DO UPDATE SET signature = EXCLUDED.signature
             WHERE gs25_receiving_reminder.signature IS DISTINCT FROM EXCLUDED.signature
            RETURNING id
        """, (key, signature))
        return bool(self.env.cr.fetchone())

    @api.model
    def _gs25_batches(self, records, domain):
        last_id = 0
        while batch := records.search([*domain, ("id", ">", last_id)], order="id", limit=100):
            yield batch
            last_id = batch[-1].id

    @api.model
    def _gs25_managers(self, record):
        company = record.company_id
        return self.env.ref("gs25_receiving.group_receiving_manager").all_user_ids.filtered(
            lambda user: user.active and not user.share and company in user.company_ids
            and record.with_user(user).with_context(allowed_company_ids=[company.id]).has_access("read")
        )

    @api.model
    def _cron_gs25_sla(self):
        now = fields.Datetime.now()
        policies = self.env["gs25.receiving.resolution.policy"].search([("company_id", "in", self.env.companies.ids)])
        for policy in policies:
            company = policy.company_id
            cases = self.env["gs25.receiving.exception"].with_context(allowed_company_ids=[company.id])
            limit = fields.Datetime.add(now, minutes=policy.sla_reminder_lead_minutes)
            domain = [
                ("company_id", "=", company.id), ("forwarded_at", "!=", False),
                ("state", "not in", ("closed", "cancelled")),
                "|", "&", ("dw_responded_at", "=", False), ("response_due_at", "<=", limit),
                ("resolution_due_at", "<=", limit),
            ]
            for batch in self._gs25_batches(cases, domain):
                # The same picking is locked by the RC-4 case transitions.
                _lock_stock_records(batch.picking_id)
                batch.invalidate_recordset()
                for case in batch:
                    if case.state in ("closed", "cancelled") or not case._gs25_source_current():
                        continue
                    if (case.picking_id.state == "cancel" or not case.picking_id.gs25_receipt_scope
                            or case.store_warehouse_id != company._gs25_get_store_warehouse()
                            or case.central_warehouse_id != company._gs25_get_central_warehouse()):
                        continue
                    deadlines = (
                        ("response", case.response_due_at if not case.dw_responded_at else False,
                         "warehouse", "phản hồi kho tổng"),
                        ("resolution", case.resolution_due_at, "manager", "xử lý ngoại lệ"),
                    )
                    for stage, due, role, label in deadlines:
                        if not due or due > limit:
                            continue
                        users = case._gs25_notification_users(role)
                        status = "overdue" if now > due else "due"
                        key = f"sla:{case.id}:{stage}"
                        if users and self._gs25_claim(key, f"{due}:{status}"):
                            when = "Quá hạn" if status == "overdue" else "Đến hạn"
                            case._gs25_notify_users(users, f"GS25 - {when} {label}")

    @api.model
    def _cron_gs25_quarantine(self):
        now = fields.Datetime.now()
        action = self.env.ref("gs25_receiving.action_report_quarantine")
        policies = self.env["gs25.receiving.resolution.policy"].search([
            ("company_id", "in", self.env.companies.ids), ("quarantine_reminder_minutes", ">", 0),
        ])
        for policy in policies:
            company = policy.company_id
            reports = self.env["gs25.receiving.report.quarantine"].with_context(allowed_company_ids=[company.id])
            limit = fields.Datetime.subtract(now, minutes=policy.quarantine_reminder_minutes)
            domain = [("company_id", "=", company.id), ("quantity", ">", 0), ("isolation_at", "<=", limit)]
            for batch in self._gs25_batches(reports, domain):
                for report in batch:
                    users = self._gs25_managers(report)
                    key = f"quarantine:{company.id}:{report.location_id.id}:{report.product_id.id}:{report.lot_id.id or 0}"
                    if users and self._gs25_claim(key, str(report.isolation_at)):
                        self.env["mail.thread"].with_context(mail_notify_force_send=False).message_notify(
                            partner_ids=users.partner_id.ids, author_id=self.env.ref("base.partner_root").id,
                            subject="GS25 - Tồn cách ly cần xử lý",
                            body=Markup(
                                '<p>%s · %s · %s</p><p>%s</p>'
                                '<p><a href="/odoo/action-%s">Xem báo cáo tồn cách ly</a></p>'
                            ) % (report.product_id.display_name, report.lot_id.name or "Không theo lô",
                                 report.location_id.display_name, report.cases or "", action.id),
                        )

    @api.model
    def _cron_gs25_shelf(self):
        action = self.env.ref("gs25_receiving.action_shelf_need")
        rules = self.env["gs25.receiving.shelf.rule"].with_context(active_test=False)
        for batch in self._gs25_batches(rules, [("company_id", "in", self.env.companies.ids)]):
            for rule in batch:
                key = f"shelf:{rule.id}"
                scoped = rule.with_context(allowed_company_ids=[rule.company_id.id])
                active = rule.active and rule.layout_id.active
                if not active or not scoped._gs25_shelf_snapshot()["need"]:
                    self.env.cr.execute("""
                        UPDATE gs25_receiving_reminder SET signature = 'clear'
                         WHERE key = %s AND signature != 'clear'
                    """, (key,))
                    continue
                users = self._gs25_managers(scoped)
                if users and self._gs25_claim(key, "needed"):
                    self.env["mail.thread"].with_context(mail_notify_force_send=False).message_notify(
                        model=rule._name, res_id=rule.id,
                        partner_ids=users.partner_id.ids, author_id=self.env.ref("base.partner_root").id,
                        subject="GS25 - Kệ cần bổ sung",
                        body=Markup('<p>%s · %s</p><p><a href="/odoo/action-%s/%s">Xem nhu cầu kệ</a></p>') % (
                            rule.product_id.display_name, rule.shelf_id.display_name, action.id, rule.id,
                        ),
                    )
