from odoo import fields, models
from odoo.exceptions import ValidationError


class GS25ReplenishmentLifecycleWizard(models.TransientModel):
    _name = "gs25.replenishment.lifecycle.wizard"
    _description = "Trả bổ sung hoặc hủy phiếu đề xuất GS25"

    proposal_id = fields.Many2one(
        "gs25.replenishment.proposal", string="Phiếu đề xuất",
        required=True, readonly=True,
    )
    operation = fields.Selection(
        [("return", "Trả bổ sung"), ("cancel", "Hủy phiếu")],
        string="Thao tác", required=True, readonly=True,
    )
    suggested_qty_summary = fields.Char(related="proposal_id.suggested_qty_summary")
    reason = fields.Text(string="Lý do", required=True)

    def action_confirm(self):
        self.ensure_one()
        if not self.proposal_id.exists():
            raise ValidationError("Không tìm thấy phiếu đề xuất.")

        if self.operation == "return":
            self.proposal_id._gs25_return_for_update(self.reason)
        else:
            self.proposal_id._gs25_cancel(self.reason)

        return {"type": "ir.actions.act_window_close"}
