
from odoo import models, fields, api


class GS25ReceivingDiscrepancy(models.Model):
    _name = 'gs25.receiving.discrepancy'
    _description = 'GS25 Receiving Quantity Discrepancy'
    _order = 'create_date desc'
    _unique_move = models.Constraint(
        'UNIQUE(move_id)',
        'Mỗi dòng hàng nhập kho chỉ được có một hồ sơ sai lệch.',
    )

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

    expected_qty = fields.Float(
        string='Số lượng dự kiến',
        related='move_id.product_uom_qty',
        readonly=True,
    )

    received_qty = fields.Float(
        string='Số lượng thực nhận',
        related='move_id.quantity',
        readonly=True,
    )

    difference_qty = fields.Float(
        string='Số lượng chênh lệch',
        compute='_compute_difference_qty',
    )

    reason = fields.Text(
        string='Lý do sai lệch',
    )

    evidence_attachment_ids = fields.Many2many(
        'ir.attachment',
        'gs25_discrepancy_attachment_rel',
        'discrepancy_id',
        'attachment_id',
        string='Bằng chứng kiểm đếm',
        help='Video, hình ảnh hoặc tài liệu chứng minh sai lệch.',
    )

    state = fields.Selection(
        [
            ('draft', 'Nháp'),
            ('pending', 'Chờ xác nhận'),
            ('approved', 'Đã xác nhận'),
            ('rejected', 'Yêu cầu chỉnh sửa'),
        ],
        string='Trạng thái',
        default='draft',
        required=True,
    )

    @api.depends('expected_qty', 'received_qty')
    def _compute_difference_qty(self):
        for record in self:
            record.difference_qty = (
                record.received_qty - record.expected_qty
            )