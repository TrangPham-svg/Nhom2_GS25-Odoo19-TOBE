from odoo import fields, models
from odoo.exceptions import AccessError, ValidationError


class ReceivingShelfPreview(models.TransientModel):
    _name = "gs25.receiving.shelf.preview"
    _description = "Xem trước phiếu bổ sung lên kệ"

    rule_id = fields.Many2one("gs25.receiving.shelf.rule", required=True, readonly=True, ondelete="cascade")
    product_id = fields.Many2one("product.product", readonly=True, string="Sản phẩm")
    uom_id = fields.Many2one("uom.uom", readonly=True, string="Đơn vị tính")
    uom_label = fields.Char(readonly=True, string="Đơn vị tính")
    storage_id = fields.Many2one("stock.location", readonly=True, string="Kho lưu trữ nguồn")
    shelf_id = fields.Many2one("stock.location", readonly=True, string="Kệ bán hàng đích")
    transfer_qty = fields.Float(readonly=True, digits="Product Unit", string="Số lượng đề xuất chuyển")
    lot_preview = fields.Text(readonly=True, string="Phân bổ theo lô FEFO")
    preview_values = fields.Json(readonly=True)
    receipt_id = fields.Integer(readonly=True)
    picking_id = fields.Many2one("stock.picking", readonly=True, ondelete="set null")

    def action_confirm(self):
        self.ensure_one()
        self.check_access("read")
        if self.create_uid != self.env.user:
            raise AccessError("Chỉ người mở bản xem trước mới được xác nhận lập phiếu.")
        with self.env.cr.savepoint():
            self.env.cr.execute("SELECT id FROM gs25_receiving_shelf_preview WHERE id = %s FOR UPDATE", (self.id,))
            if not self.env.cr.fetchone():
                raise ValidationError("Bản xem trước đã hết hiệu lực. Hãy mở lại từ danh sách nhu cầu.")
            self.invalidate_recordset()
            self.check_access("read")
            self.rule_id._gs25_check_actor()
            if self.picking_id:
                self.picking_id.check_access("read")
                return self.picking_id._gs25_shelf_form_action()
            action = self.rule_id._gs25_plan_shelf(self.receipt_id, self.preview_values)
            self.sudo().picking_id = action["res_id"]
            return action
