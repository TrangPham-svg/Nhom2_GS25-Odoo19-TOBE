from odoo import _, api, fields, models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    gs25_gw_count_ids = fields.Many2many(
        "gs25.receiving.count.line", compute="_compute_gs25_gw_lines",
        string="Dòng kiểm đếm hiện hành", groups="gs25_receiving.group_receiving_user",
    )
    gs25_gw_quality_ids = fields.Many2many(
        "gs25.receiving.quality.line", compute="_compute_gs25_gw_lines",
        string="Dòng kiểm tra chất lượng hiện hành", groups="gs25_receiving.group_receiving_user",
    )

    @api.depends_context("uid")
    @api.depends("gs25_count_revision", "gs25_quality_revision", "gs25_count_line_ids", "gs25_quality_line_ids")
    def _compute_gs25_gw_lines(self):
        counts = self.env["gs25.receiving.count.line"]
        checks = self.env["gs25.receiving.quality.line"]
        operator = self.env.user._gs25_inventory_role() != "dw"
        for receipt in self:
            allowed = operator and receipt.gs25_receipt_scope
            receipt.gs25_gw_count_ids = counts.search([
                ("picking_id", "=", receipt.id), ("revision", "=", receipt.gs25_count_revision),
            ]) if allowed else counts
            receipt.gs25_gw_quality_ids = checks.search([
                ("picking_id", "=", receipt.id), ("revision", "=", receipt.gs25_quality_revision),
                ("count_line_id.revision", "=", receipt.gs25_count_revision),
            ]) if allowed else checks


class ReceivingCountLine(models.Model):
    _inherit = "gs25.receiving.count.line"

    @api.onchange("counted_qty")
    def _onchange_gs25_gw_counted_qty(self):
        # Presentation: changing a marked quantity requires marking it again before saving.
        self.is_counted = False

    def action_gs25_gw_open_line(self):
        self.ensure_one()
        self.check_access("read")
        self.picking_id.check_access("read")
        return {
            "type": "ir.actions.act_window", "name": _("Dòng kiểm đếm"),
            "res_model": self._name, "res_id": self.id, "target": "new",
            "views": [(self.env.ref("gs25_receiving.view_receiving_count_form").id, "form")],
            "context": {"create": False, "delete": False, "form_view_initial_mode": "edit" if self.can_edit else "readonly"},
        }


class ReceivingQualityLine(models.Model):
    _inherit = "gs25.receiving.quality.line"

    gs25_gw_quality_progress = fields.Char(string="Tiến độ ghi nhận", compute="_compute_gs25_gw_qc_labels")
    gs25_gw_threshold = fields.Char(string="Ngưỡng HSD", compute="_compute_gs25_gw_qc_labels")

    def _compute_gs25_gw_qc_labels(self):
        for line in self:
            if line.checked_at:
                line.gs25_gw_quality_progress = _("Đã chốt")
                threshold = line.minimum_shelf_life_days
            else:
                has_input = (
                    line.observed_lot or line.lot_check != "pending" or line.packaging or line.seal
                    or line.condition or line.storage or line.reason_ids or line.reason_allocation_ids
                    or line.evidence_ids or line.note or line.accepted_qty or line.rejected_qty or line.explicit_split
                )
                line.gs25_gw_quality_progress = _("Nháp") if has_input else _("Chưa kiểm")
                _status, _expiry, threshold, _days = line._gs25_expiry_assessment(fields.Datetime.now())
            line.gs25_gw_threshold = _("%s ngày", threshold)

    def action_gs25_gw_open_line(self):
        self.ensure_one()
        self.check_access("read")
        self.picking_id.check_access("read")
        return {
            "type": "ir.actions.act_window", "name": _("Kiểm tra chất lượng"),
            "res_model": self._name, "res_id": self.id, "target": "new",
            "views": [(self.env.ref("gs25_receiving.view_receiving_quality_form").id, "form")],
            "context": {"create": False, "delete": False, "form_view_initial_mode": "edit" if self.can_edit else "readonly"},
        }

