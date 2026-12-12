from odoo import fields, models
from odoo.exceptions import AccessError, ValidationError


class ReceivingOperation(models.TransientModel):
    _name = "gs25.receiving.operation"
    _description = "Xác nhận thao tác tiếp nhận GS25"

    picking_id = fields.Many2one("stock.picking", required=True, readonly=True, string="Phiếu tiếp nhận")
    operation = fields.Selection([
        ("start", "Bắt đầu tiếp nhận"), ("recount", "Yêu cầu kiểm đếm lại"),
        ("quality", "Yêu cầu kiểm tra chất lượng lại"),
        ("count_video", "Thêm video kiểm đếm"),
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
                if any(file.create_uid != self.env.user or file.res_model != self._name
                       or file.res_id not in (0, self.id) or file.public or file.access_token
                       or file.type != "binary" for file in attachments):
                    raise AccessError("Chỉ đính kèm tệp riêng đã tải lên cho thao tác tiếp nhận này.")
            self.picking_id._gs25_start_receiving(handover, self.note, attachments)
            own = attachments.filtered(lambda a: (
                a.create_uid == self.env.user and a.res_model == self._name and a.res_id in (0, self.id)
            ))
            if own:
                own.sudo().write({"res_model": "stock.picking", "res_id": self.picking_id.id})
                for file in own:
                    mimetype = file._gs25_video_type()
                    if mimetype:
                        file.sudo().write({"gs25_count_video": True, "mimetype": mimetype})
        elif self.operation == "count_video":
            self.picking_id._gs25_add_count_video(self)
        else:
            self.picking_id._gs25_reopen_receiving(self.operation, self.note)
        return {"type": "ir.actions.act_window_close"}
