from collections import defaultdict

from odoo import api, fields, models

from .weekly_inspection import MANAGER


class DateCheckLotReporting(models.Model):
    _inherit = "stock.lot"

    gs25_dc_quarantine_qty = fields.Float(
        compute="_compute_dc_stock_report", search="_search_dc_quarantine_qty", string="Tồn cách ly NVT",
    )
    gs25_dc_stock_positions = fields.Char(compute="_compute_dc_stock_report", string="Vị trí và số lượng")
    gs25_dc_days_remaining = fields.Integer(compute="_compute_dc_days_remaining", string="Ngày HSD còn lại")
    gs25_monitor_owner_id = fields.Many2one("res.users", readonly=True, copy=False, string="Người kiểm tra lại")
    gs25_monitor_completed_at = fields.Datetime(readonly=True, copy=False, string="Đã kiểm tra lại lúc")

    def _get_gs25_handling_fields(self):
        return super()._get_gs25_handling_fields() | {"gs25_monitor_owner_id", "gs25_monitor_completed_at"}

    @api.model
    def _gs25_dc_report_quarantine_domain(self):
        if "gs25.receiving.quarantine.config" not in self.env:
            return [("id", "=", 0)]
        config = self.env["gs25.receiving.quarantine.config"].sudo().search([
            ("company_id", "=", self.env.company.id),
        ], limit=1)
        return [("company_id", "=", self.env.company.id), ("location_id", "child_of", config.root_id.id),
                ("location_id.usage", "=", "internal")] if config else [("id", "=", 0)]

    @api.depends_context("company")
    def _compute_dc_stock_report(self):
        Quant = self.env["stock.quant"].sudo()
        domain = self._gs25_dc_report_quarantine_domain()
        lots = [lot.id for lot in self if lot.id]
        quarantined = Quant._read_group([*domain, ("lot_id", "in", lots)], ["lot_id", "location_id"], ["quantity:sum"])
        by_lot = defaultdict(list)
        totals = defaultdict(float)
        for lot, location, qty in quarantined:
            totals[lot.id] += qty
            if qty:
                by_lot[lot.id].append("%s (%s cách ly)" % (location.complete_name, f"{qty:g}"))
        root = self._get_gs25_nvt_location()
        if root:
            stock = Quant._read_group([*self._gs25_sales_quant_domain(root), ("lot_id", "in", lots)],
                                      ["lot_id", "location_id"], ["quantity:sum"])
            for lot, location, qty in stock:
                if qty:
                    by_lot[lot.id].append("%s (%s tồn bán)" % (location.complete_name, f"{qty:g}"))
        for lot in self:
            lot.gs25_dc_quarantine_qty = totals[lot.id]
            lot.gs25_dc_stock_positions = " · ".join(by_lot[lot.id])

    @api.model
    def _search_dc_quarantine_qty(self, operator, value):
        if operator != ">" or value != 0:
            return NotImplemented
        rows = self.env["stock.quant"].sudo()._read_group([
            *self._gs25_dc_report_quarantine_domain(), ("lot_id", "!=", False),
        ], ["lot_id"], ["quantity:sum"])
        return [("id", "in", [lot.id for lot, qty in rows if qty > 0])]

    @api.depends("expiration_date")
    @api.depends_context("tz")
    def _compute_dc_days_remaining(self):
        today = fields.Date.context_today(self)
        for lot in self:
            lot.gs25_dc_days_remaining = (
                (fields.Date.context_today(lot, lot.expiration_date) - today).days if lot.expiration_date else 0
            )

    def _gs25_mark_recheck_completed(self, actor):
        for lot in self:
            if lot.gs25_handling_status != "monitor" or lot.gs25_monitor_completed_at:
                continue
            if lot.gs25_monitor_owner_id != actor and not actor.has_group(MANAGER):
                continue
            # The caller has just persisted a checked visit or a complete count for this lot.
            super(DateCheckLotReporting, lot.sudo()).write({
                "gs25_monitor_completed_at": fields.Datetime.now(), "gs25_reminder_sent": True,
            })
