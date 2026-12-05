from odoo import fields, models
from odoo.exceptions import ValidationError


class ReceivingOperation(models.TransientModel):
    _name = "gs25.receiving.operation"
    _description = "Xác nhận thao tác tiếp nhận GS25"

    picking_id = fields.Many2one("stock.picking", required=True, readonly=True, string="Phiếu tiếp nhận")
    operation = fields.Selection([
        ("start", "Bắt đầu tiếp nhận"), ("recount", "Yêu cầu kiểm đếm lại"),
        ("quality", "Yêu cầu kiểm tra chất lượng lại"),
    ], required=True, readonly=True, string="Thao tác")
    handover = fields.Char(string="Thông tin bàn giao")
    note = fields.Text(string="Ghi chú hoặc lý do")
    attachment_ids = fields.Many2many("ir.attachment", string="Bằng chứng bàn giao")

    def action_confirm(self):
        self.ensure_one()
        if self.operation == "start":
            handover = (self.handover or "").strip()
            if not handover:
                raise ValidationError("Vui lòng nhập thông tin bàn giao.")
            attachments = self.attachment_ids
            if attachments:
                attachments.check_access("read")
            self.picking_id._gs25_start_receiving(handover, self.note, attachments)
            own = attachments.filtered(lambda a: (
                a.create_uid == self.env.user and a.res_model == self._name and a.res_id in (0, self.id)
            ))
            if own:
                own.sudo().write({"res_model": "stock.picking", "res_id": self.picking_id.id})
        else:
            self.picking_id._gs25_reopen_receiving(self.operation, self.note)
        return {"type": "ir.actions.act_window_close"}
