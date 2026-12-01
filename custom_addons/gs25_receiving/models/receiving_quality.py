
from odoo import api, fields, models
from odoo.exceptions import ValidationError


class GS25ReceivingQuality(models.Model):
    _name = 'gs25.receiving.quality'
    _description = 'GS25 Receiving Quality Inspection'
    _order = 'create_date desc'

    picking_id = fields.Many2one(
        'stock.picking',
        string='Phiếu nhập kho',
        required=True,
        ondelete='cascade',
    )

    move_id = fields.Many2one(
        'stock.move',
        string='Dòng hàng nhập kho',
        required=True,
        ondelete='cascade',
    )

    product_id = fields.Many2one(
        'product.product',
        string='Sản phẩm',
        related='move_id.product_id',
        store=True,
        readonly=True,
    )

    received_qty = fields.Float(
        string='Số lượng thực nhận',
        related='move_id.quantity',
        readonly=True,
    )

    packaging_status = fields.Selection(
        [
            ('good', 'Bao bì nguyên vẹn'),
            ('damaged', 'Bao bì hư hỏng'),
        ],
        string='Tình trạng bao bì',
        required=True,
        default='good',
    )

    lot_code = fields.Char(
        string='Mã lô hàng',
    )

    expiration_date = fields.Date(
        string='Ngày hết hạn',
    )

    quality_status = fields.Selection(
        [
            ('pending', 'Chưa kiểm tra'),
            ('passed', 'Đạt'),
            ('failed', 'Không đạt'),
        ],
        string='Kết quả kiểm tra',
        default='pending',
        required=True,
    )

    rejected_qty = fields.Float(
        string='Số lượng không đạt',
        default=0.0,
    )

    rejection_reason = fields.Text(
        string='Lý do hàng không đạt',
    )

    note = fields.Text(
        string='Ghi chú kiểm tra',
    )

    @api.constrains(
        'rejected_qty',
        'received_qty',
        'quality_status',
        'rejection_reason',
    )
    def _check_rejected_qty(self):
        for record in self:
            if record.rejected_qty < 0:
                raise ValidationError(
                    'Số lượng không đạt không được âm.'
                )

            if record.rejected_qty > record.received_qty:
                raise ValidationError(
                    'Số lượng không đạt không được lớn hơn số lượng thực nhận.'
                )

            if record.quality_status == 'failed':
                if record.rejected_qty <= 0:
                    raise ValidationError(
                        'Hàng không đạt phải có số lượng không đạt lớn hơn 0.'
                    )

                if not record.rejection_reason:
                    raise ValidationError(
                        'Vui lòng nhập lý do hàng không đạt.'
                    )

            if record.quality_status == 'passed' and record.rejected_qty:
                raise ValidationError(
                    'Hàng đạt không được có số lượng không đạt.'
                )

    @api.constrains('picking_id', 'move_id')
    def _check_picking_move(self):
        for record in self:
            if record.move_id.picking_id != record.picking_id:
                raise ValidationError(
                    'Dòng hàng không thuộc phiếu nhập kho đã chọn.'
                )