
from odoo import models, fields


class GS25ReceivingPicking(models.Model):
    _inherit = 'stock.picking'

    gs25_receiving_note = fields.Text(
        string='Ghi chú nhập kho',
        help='Ghi chú bổ sung khi tiếp nhận hàng tại GS25.'
    )

    gs25_receiving_checked = fields.Boolean(
        string='Đã kiểm đếm',
        default=False,
        copy=False
    )

    gs25_receiving_location_id = fields.Many2one(
        'stock.location',
        string='Vị trí lưu trữ dự kiến',
        domain="[('usage', '=', 'internal')]",
        help='Vị trí dự kiến lưu trữ hàng sau khi nhập kho.'
    )
