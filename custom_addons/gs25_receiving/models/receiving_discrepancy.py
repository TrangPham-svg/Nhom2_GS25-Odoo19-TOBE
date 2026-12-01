
from odoo import models, fields, api
from odoo.exceptions import UserError

class GS25ReceivingDiscrepancy(models.Model):
    _name = 'gs25.receiving.discrepancy'
    _inherit = ['mail.thread', 'mail.activity.mixin']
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
        store=True,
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
    @api.constrains('picking_id', 'move_id')
    def _check_picking_move(self):
        for record in self:
            if record.move_id.picking_id != record.picking_id:
                raise UserError(
                    'Dòng hàng không thuộc phiếu nhập kho đã chọn.'
                )

    def write(self, vals):
        protected_fields = {
            'picking_id',
            'move_id',
            'reason',
            'evidence_attachment_ids',
        }

        if protected_fields.intersection(vals):
            for record in self:
                if record.state not in ('draft', 'rejected'):
                    raise UserError(
                        'Hồ sơ đã gửi quản lý hoặc đã xác nhận. '
                        'Không thể chỉnh sửa thông tin sai lệch.'
                    )

        if 'state' in vals:
            if not self.env.context.get(
                'gs25_discrepancy_state_action'
            ):
                raise UserError(
                    'Trạng thái hồ sơ chỉ được thay đổi '
                    'bằng các nút xử lý.'
                )

        return super().write(vals)
    def action_submit(self):
        for record in self:
            if record.state not in ('draft', 'rejected'):
                raise UserError(
                    'Hồ sơ không ở trạng thái cho phép gửi.'
                )

            if not record.reason or not record.reason.strip():
                raise UserError(
                    'Vui lòng nhập lý do sai lệch.'
                )

            managers = self.env.ref(
                'stock.group_stock_manager'
            ).users.filtered(
                lambda user: user.active
            )

            if not managers:
                raise UserError(
                    'Chưa có quản lý kho để nhận thông báo.'
                )

            record.with_context(
                gs25_discrepancy_state_action=True
            ).write({'state': 'pending'})

            for manager in managers:
                existing = record.activity_ids.filtered(
                    lambda activity:
                    activity.user_id == manager
                    and activity.activity_type_id ==
                    self.env.ref('mail.mail_activity_data_todo')
                )

                if not existing:
                    record.activity_schedule(
                        'mail.mail_activity_data_todo',
                        user_id=manager.id,
                        summary='Xác nhận sai lệch nhập kho GS25',
                        note='Có hồ sơ sai lệch đang chờ xác nhận.',
                    )
    def _gs25_complete_activities(self):
        activity_type = self.env.ref(
            'mail.mail_activity_data_todo'
        )

        for record in self:
            activities = record.activity_ids.filtered(
                lambda activity:
                activity.activity_type_id == activity_type
                and activity.summary ==
                'Xác nhận sai lệch nhập kho GS25'
            )
            if activities:
                activities.action_feedback(
                    feedback='Đã xử lý hồ sơ sai lệch GS25.'
                )
    def action_approve(self):
        if not self.env.user.has_group('stock.group_stock_manager'):
            raise UserError('Chỉ quản lý kho mới được xác nhận.')

        for record in self:
            if record.state != 'pending':
                raise UserError(
                    'Hồ sơ phải ở trạng thái chờ xác nhận.'
                )

            record.with_context(
                gs25_discrepancy_state_action=True
            ).write({'state': 'approved'})
            record._gs25_complete_activities()
    def action_reject(self):
        if not self.env.user.has_group('stock.group_stock_manager'):
            raise UserError(
                'Chỉ quản lý kho mới được yêu cầu chỉnh sửa.'
            )

        for record in self:
            if record.state != 'pending':
                raise UserError(
                    'Hồ sơ phải ở trạng thái chờ xác nhận.'
                )

            record.with_context(
                gs25_discrepancy_state_action=True
            ).write({'state': 'rejected'})
            record._gs25_complete_activities()