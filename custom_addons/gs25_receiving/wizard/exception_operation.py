from odoo import fields, models
from odoo.exceptions import AccessError


class ReceivingExceptionReason(models.TransientModel):
    _name = "gs25.receiving.exception.reason"
    _description = "Lý do thao tác hồ sơ ngoại lệ"

    exception_id = fields.Many2one("gs25.receiving.exception", required=True, readonly=True, string="Hồ sơ")
    operation = fields.Selection([("supplement", "Trả bổ sung"), ("cancel", "Hủy hồ sơ")],
                                 required=True, readonly=True, string="Thao tác")
    reason = fields.Text(required=True, string="Lý do")

    def action_confirm(self):
        self.ensure_one()
        self.exception_id._gs25_apply_reason(self.operation, self.reason)
        return {"type": "ir.actions.act_window_close"}


class ReceivingIsolation(models.TransientModel):
    _name = "gs25.receiving.isolation"
    _description = "Ghi nhận cách ly vật lý GS25"

    line_id = fields.Many2one("gs25.receiving.exception.line", required=True, readonly=True, string="Dòng KĐ")
    is_adjustment = fields.Boolean(readonly=True)
    source_qty = fields.Float(related="line_id.quantity", compute_sudo=False, string="Số lượng không đạt")
    previous_qty = fields.Float(related="line_id.isolated_qty", compute_sudo=False, string="Đã ghi cách ly")
    quantity = fields.Float(required=True, digits="Product Unit", string="Tổng lượng đã tách riêng")
    note = fields.Text(string="Ghi chú hoặc căn cứ xác minh")
    overlap_status = fields.Selection(related="line_id.overlap_status", string="Đối chiếu SL")
    overlap_known = fields.Boolean(string="Đã xác minh lượng giao nhau với SL")
    overlap_qty = fields.Float(digits="Product Unit", string="Lượng giao nhau")
    evidence_ids = fields.Many2many("ir.attachment", string="Tệp bằng chứng cách ly")

    def action_confirm(self):
        self.ensure_one()
        attachments = self.evidence_ids
        attachments.check_access("read")
        if any(a.res_model != self._name or a.res_id not in (0, self.id)
               or a.create_uid != self.env.user or a.public or a.access_token for a in attachments):
            raise AccessError("Chỉ dùng tệp riêng được chính bạn tải lên cho lần ghi nhận cách ly này.")
        self.line_id._gs25_isolate(self.quantity, self.note, self.overlap_known, self.overlap_qty, attachments,
                                   adjust=self.is_adjustment)
        if attachments:
            attachments.sudo().write({"res_model": self.line_id._name, "res_id": self.line_id.id})
        return {"type": "ir.actions.act_window_close"}
