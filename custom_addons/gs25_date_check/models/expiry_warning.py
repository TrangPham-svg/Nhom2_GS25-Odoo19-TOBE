from collections import defaultdict

from markupsafe import Markup

from odoo import api, fields, models
from odoo.tools.misc import formatLang, format_datetime


EXPIRY_STAGES = (("near_expiry", "Cận hạn"), ("expired", "Hết hạn"))


class GS25ExpiryNotice(models.Model):
    _name = "gs25.date.check.expiry.notice"
    _description = "Dấu vết gửi cảnh báo hạn sử dụng GS25"
    _log_access = False

    company_id = fields.Many2one("res.company", required=True, ondelete="cascade")
    location_id = fields.Many2one("stock.location", required=True, ondelete="cascade")
    lot_id = fields.Many2one("stock.lot", required=True, ondelete="cascade")
    expiration_date = fields.Datetime(required=True)
    stage = fields.Selection(EXPIRY_STAGES, required=True)
    user_id = fields.Many2one("res.users", required=True, ondelete="cascade")

    _unique_notice = models.Constraint(
        "UNIQUE(company_id, location_id, lot_id, expiration_date, stage, user_id)",
        "Cảnh báo này đã được gửi cho người nhận.",
    )


class GS25StockLotExpiryWarning(models.Model):
    _inherit = "stock.lot"

    @api.model
    def _gs25_expiry_warning_quant_domain(self, location):
        company = self.env.company
        domain = [
            ("company_id", "=", company.id), ("location_id.company_id", "=", company.id),
            ("location_id", "child_of", location.id), ("location_id.usage", "=", "internal"),
            ("location_id.active", "=", True),
        ]
        blocked = self.env["stock.location"]
        if "gs25.receiving.quarantine.config" in self.env:
            blocked |= self.env["gs25.receiving.quarantine.config"].search([
                ("company_id", "=", company.id),
            ]).root_id
        if "gs25_inventory_destination" in self.env["stock.picking"]._fields:
            blocked |= self.env["stock.picking"].search([
                ("company_id", "=", company.id), ("state", "=", "done"),
                ("gs25_inventory_destination", "=", "quarantine"),
            ]).location_dest_id
        if blocked:
            domain.extend(["!", ("location_id", "child_of", blocked.ids)])
        return domain

    @api.model
    def _gs25_cron_expiry_warning(self):
        users = self.env.ref("gs25_date_check.group_gs25_date_check_user").all_user_ids.filtered(
            lambda user: user.active and not user.share
            and not self.env["gs25.date.check.record"]._gs25_is_warehouse_actor(user)
        )
        for company in users.company_ids:
            lots = self.with_context(allowed_company_ids=[company.id], tz=company.partner_id.tz or "Asia/Ho_Chi_Minh")
            recipients = users.filtered(lambda user: company in user.company_ids)
            lots._gs25_send_company_expiry_warnings(recipients)

    @api.model
    def _gs25_send_company_expiry_warnings(self, recipients):
        company = self.env.company
        location = self._get_gs25_nvt_location()
        if not location or not location.active:
            return

        Quant = self.env["stock.quant"]
        Notice = self.env["gs25.date.check.expiry.notice"]
        stages = dict(EXPIRY_STAGES)
        quant_domain = self._gs25_sales_quant_domain(location)
        candidates = self.search([
            ("company_id", "in", [False, company.id]), ("gs25_expiry_status", "in", list(stages)),
        ], order="id")
        stock = dict(Quant._read_group([*quant_domain, ("lot_id", "in", candidates.ids)], ["lot_id"], ["quantity:sum"]))
        form = self.env.ref("gs25_date_check.view_gs25_expiry_warning_lot_form")
        author = self.env.ref("base.partner_root")

        batches = defaultdict(list)
        for lot in candidates:
            if lot.product_id.uom_id.compare(stock.get(lot, 0), 0) <= 0:
                continue
            self.env.cr.execute("SELECT id FROM stock_lot WHERE id = %s FOR UPDATE SKIP LOCKED", (lot.id,))
            if not self.env.cr.fetchone():
                continue
            lot.invalidate_recordset()
            stage = lot.gs25_expiry_status
            if stage not in stages or (lot.company_id and lot.company_id != company):
                continue

            notice = {
                "company_id": company.id, "location_id": location.id, "lot_id": lot.id,
                "expiration_date": lot.expiration_date, "stage": stage,
            }
            sent = Notice.search([(key, "=", value) for key, value in notice.items()]).user_id
            pending = (recipients - sent).filtered(lambda user: lot.with_user(user).with_context(
                allowed_company_ids=[company.id]
            ).has_access("read"))
            if not pending:
                continue

            [(quantity,)] = Quant._read_group([
                *quant_domain, ("lot_id", "=", lot.id), ("product_id", "=", lot.product_id.id),
            ], [], ["quantity:sum"])
            if lot.product_id.uom_id.compare(quantity or 0, 0) <= 0:
                continue
            body = Markup(
                    "<p><strong>%s</strong></p>"
                    "<p>Công ty: %s<br/>Vị trí tồn bán: %s<br/>Sản phẩm: %s<br/>Lô: %s<br/>"
                    "Hạn sử dụng: %s<br/>Tồn hiện có: %s %s</p>"
                    '<p><a href="/odoo/stock.lot/%s?view_id=%s">Mở lô trong Kiểm tra hạn sử dụng</a></p>'
                ) % (
                    stages[stage], company.display_name, location.complete_name, lot.product_id.display_name, lot.name,
                    format_datetime(self.env, lot.expiration_date, tz=self.env.context["tz"], dt_format="dd/MM/yyyy HH:mm"),
                    formatLang(self.env, quantity, dp="Product Unit"), lot.product_id.uom_id.name,
                    lot.id, form.id,
            )
            batches[stage, tuple(sorted(pending.ids))].append((lot, body))
            Notice.create([dict(notice, user_id=user.id) for user in pending])
        for (stage, ids), rows in batches.items():
            first = rows[0][0]
            subject = first.name if len(rows) == 1 else "%s lô tại NVT" % len(rows)
            first.with_context(mail_notify_force_send=False).message_notify(
                partner_ids=recipients.browse(ids).partner_id.ids, author_id=author.id,
                subject=f"GS25 - {stages[stage]} - {subject}",
                body=Markup("").join(body for _lot, body in rows),
            )
