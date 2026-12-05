from odoo import fields, models


class ReceivingStockOperation(models.TransientModel):
    _name = "gs25.receiving.stock.operation"
    _description = "Xác nhận ghi nhận nhập và cách ly GS25"

    picking_id = fields.Many2one("stock.picking", required=True, readonly=True, string="Phiếu nhập")
    count_revision = fields.Integer(readonly=True, string="Phiên bản kiểm đếm")
    quality_revision = fields.Integer(readonly=True, string="Phiên bản QC")
    layout_fingerprint = fields.Char(readonly=True)
    allocation_fingerprint = fields.Char(readonly=True)
    summary = fields.Text(readonly=True, string="Phân bổ theo dòng và lô")
    allocation_table = fields.Html(readonly=True, string="Phân bổ theo dòng và lô")
    intake_kind = fields.Selection([
        ("store", "Nhập kho"), ("both", "Nhập và cách ly"), ("quarantine", "Cách ly"),
    ], readonly=True)

    def action_confirm(self):
        self.ensure_one()
        self.check_access("read")
        self.picking_id._gs25_confirm_intake(
            (self.count_revision, self.quality_revision), self.layout_fingerprint or "",
            self.allocation_fingerprint or "",
        )
        return {"type": "ir.actions.act_window_close"}
