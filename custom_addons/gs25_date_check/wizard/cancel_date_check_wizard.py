
from odoo import fields, models
from odoo.exceptions import ValidationError


class GS25DateCheckCancelWizard(models.TransientModel):
    _name = "gs25.date.check.cancel.wizard"
    _description = "Hủy phiếu kiểm tra GS25"

    # 1. THÔNG TIN PHIẾU KIỂM TRA

    record_id = fields.Many2one(
        "gs25.date.check.record",
        string="Phiếu kiểm tra",
        required=True,
        readonly=True,
    )

    lot_id = fields.Many2one(
        "stock.lot",
        related="record_id.lot_id",
        string="Số lô",
        readonly=True,
    )

    product_id = fields.Many2one(
        "product.product",
        related="record_id.product_id",
        string="Sản phẩm",
        readonly=True,
    )

    # 2. LÝ DO HỦY PHIẾU

    cancel_reason = fields.Text(
        string="Lý do hủy",
        required=True,
    )

    # 3. XÁC NHẬN HỦY PHIẾU

    def action_confirm_cancel(self):
        self.ensure_one()

        self.check_access("read")

        if not self.record_id.exists():
            raise ValidationError(
                "Không tìm thấy phiếu kiểm tra."
            )

        # Gọi phương thức xử lý trong model chính
        self.record_id._gs25_cancel(self.cancel_reason)

        return {
            "type": "ir.actions.act_window_close",
        }
