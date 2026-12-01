from odoo import models, fields, api
from odoo.exceptions import UserError
from odoo.tools import float_compare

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

    def action_gs25_create_discrepancies(self):
        """Create or update discrepancy records for incoming receipts."""
        self.ensure_one()
        if self.picking_type_code != 'incoming':
            raise UserError('Chỉ áp dụng cho phiếu nhập kho.')
        if not self.gs25_receiving_checked:
            raise UserError(
                'Vui lòng xác nhận đã kiểm đếm trước khi tạo hồ sơ sai lệch.'
            )

        Discrepancy = self.env['gs25.receiving.discrepancy']

        for move in self.move_ids:
            if move.state == 'cancel':
                continue

            existing = Discrepancy.search([
                ('move_id', '=', move.id),
            ], limit=1)

            if move.gs25_quantity_status == 'matched':
                continue

            if existing:
                continue

            Discrepancy.create({
                'picking_id': self.id,
                'move_id': move.id,
                'state': 'draft',
            })

        return {
            'type': 'ir.actions.act_window',
            'name': 'Hồ sơ sai lệch số lượng',
            'res_model': 'gs25.receiving.discrepancy',
            'view_mode': 'list,form',
            'domain': [('picking_id', '=', self.id)],
            'context': {'default_picking_id': self.id},
        }
    def action_gs25_create_quality_checks(self):
        """Create quality checks for incoming stock moves."""
        self.ensure_one()

        if self.picking_type_code != 'incoming':
            raise UserError(
                'Chỉ được kiểm tra chất lượng cho phiếu nhập kho.'
            )

        if self.state == 'cancel':
            raise UserError(
                'Không thể kiểm tra phiếu nhập kho đã hủy.'
            )

        if not self.gs25_receiving_checked:
            raise UserError(
                'Vui lòng xác nhận đã kiểm đếm trước khi kiểm tra chất lượng.'
            )

        Quality = self.env['gs25.receiving.quality']

        for move in self.move_ids:
            if move.state == 'cancel':
                continue

            existing = Quality.search([
                ('picking_id', '=', self.id),
                ('move_id', '=', move.id),
            ], limit=1)

            if existing:
                continue

            Quality.create({
                'picking_id': self.id,
                'move_id': move.id,
                'quality_status': 'pending',
                'handling_state': 'draft',
            })

        return {
            'type': 'ir.actions.act_window',
            'name': 'Kiểm tra chất lượng GS25',
            'res_model': 'gs25.receiving.quality',
            'view_mode': 'list,form',
            'domain': [('picking_id', '=', self.id)],
            'context': {
                'default_picking_id': self.id,
            },
        }
class GS25ReceivingMove(models.Model):
    _inherit = 'stock.move'

    gs25_quantity_difference = fields.Float(
        string='Chênh lệch số lượng',
        compute='_compute_gs25_quantity_difference',
        store=True,
        digits='Product Unit of Measure',
    )

    gs25_quantity_status = fields.Selection(
        [
            ('matched', 'Đủ'),
            ('shortage', 'Thiếu'),
            ('excess', 'Thừa'),
        ],
        string='Kết quả đối chiếu',
        compute='_compute_gs25_quantity_difference',
        store=True,
    )

    @api.depends('product_uom_qty', 'quantity')
    @api.depends('product_uom_qty', 'quantity', 'product_uom')
    def _compute_gs25_quantity_difference(self):
        for move in self:
            difference = move.quantity - move.product_uom_qty

            move.gs25_quantity_difference = difference

            comparison = float_compare(
                move.quantity,
                move.product_uom_qty,
                precision_rounding=move.product_uom.rounding,
            )

            if comparison < 0:
                move.gs25_quantity_status = 'shortage'
            elif comparison > 0:
                move.gs25_quantity_status = 'excess'
            else:
                move.gs25_quantity_status = 'matched'
