
from odoo import api, fields, models
from odoo.exceptions import ValidationError


class GS25ReceivingQuality(models.Model):
    _name = 'gs25.receiving.quality'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'GS25 Receiving Quality Inspection'
    _order = 'create_date desc'
    _unique_move = models.Constraint(
        'UNIQUE(move_id)',
        'Mỗi dòng hàng nhập kho chỉ được có một hồ sơ kiểm tra chất lượng.',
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

    handling_state = fields.Selection(
        [
            ('draft', 'Chưa gửi'),
            ('pending', 'Chờ quản lý xác nhận'),
            ('approved', 'Đã xác nhận'),
            ('revision', 'Yêu cầu chỉnh sửa'),
        ],
        string='Trạng thái xử lý',
        default='draft',
        required=True,
        tracking=True,
    )

    handling_method = fields.Selection(
        [
            ('return', 'Trả hàng về kho tổng'),
            ('dispose', 'Đề xuất tiêu hủy'),
            ('replace', 'Đề nghị đổi hàng'),
            ('other', 'Phương án khác'),
        ],
        string='Phương án xử lý',
    )

    handling_note = fields.Text(
        string='Nội dung đề xuất xử lý',
    )

    warehouse_feedback = fields.Text(
        string='Phản hồi kho tổng (mô phỏng)',
    )

    warehouse_feedback_date = fields.Datetime(
        string='Ngày ghi nhận phản hồi',
        readonly=True,
    )

    warehouse_feedback_recorded = fields.Boolean(
        string='Đã ghi nhận phản hồi kho tổng',
        default=False,
        readonly=True,
        copy=False,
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
    def action_submit_handling(self):
        activity_type = self.env.ref(
            'mail.mail_activity_data_todo'
        )
        managers = self.env.ref(
            'stock.group_stock_manager'
        ).users.filtered(lambda user: user.active)

        for record in self:
            if record.quality_status != 'failed':
                raise ValidationError(
                    'Chỉ gửi xử lý đối với hàng không đạt.'
                )

            if record.handling_state not in ('draft', 'revision'):
                raise ValidationError(
                    'Hồ sơ không ở trạng thái cho phép gửi.'
                )

            if not record.handling_method or not record.handling_note:
                raise ValidationError(
                    'Vui lòng nhập phương án và nội dung xử lý.'
                )

            if not managers:
                raise ValidationError(
                    'Chưa có quản lý kho để nhận thông báo.'
                )

            record.handling_state = 'pending'

            for manager in managers:
                existing = record.activity_ids.filtered(
                    lambda activity:
                    activity.user_id == manager
                    and activity.activity_type_id == activity_type
                    and activity.summary ==
                    'Xử lý hàng không đạt GS25'
                )

                if not existing:
                    record.activity_schedule(
                        'mail.mail_activity_data_todo',
                        user_id=manager.id,
                        summary='Xử lý hàng không đạt GS25',
                        note='Có hồ sơ hàng không đạt cần xác nhận.',
                    )

    def _complete_handling_activities(self):
        activity_type = self.env.ref(
            'mail.mail_activity_data_todo'
        )

        for record in self:
            activities = record.activity_ids.filtered(
                lambda activity:
                activity.activity_type_id == activity_type
                and activity.summary ==
                'Xử lý hàng không đạt GS25'
            )
            if activities:
                activities.action_feedback(
                    feedback='Quản lý đã xử lý hồ sơ.'
                )

    def action_approve_handling(self):
        if not self.env.user.has_group('stock.group_stock_manager'):
            raise ValidationError(
                'Chỉ quản lý kho mới được xác nhận.'
            )

        for record in self:
            if record.handling_state != 'pending':
                raise ValidationError(
                    'Hồ sơ chưa được gửi xác nhận.'
                )

            record.handling_state = 'approved'
            record._complete_handling_activities()

    def action_request_revision(self):
        if not self.env.user.has_group('stock.group_stock_manager'):
            raise ValidationError(
                'Chỉ quản lý kho mới được yêu cầu chỉnh sửa.'
            )

        for record in self:
            if record.handling_state != 'pending':
                raise ValidationError(
                    'Hồ sơ chưa được gửi xác nhận.'
                )

            record.handling_state = 'revision'
            record._complete_handling_activities()
    def action_record_warehouse_feedback(self):
        for record in self:
            if record.handling_state != 'approved':
                raise ValidationError(
                    'Hồ sơ phải được quản lý xác nhận trước.'
                )

            if record.warehouse_feedback_recorded:
                raise ValidationError(
                    'Phản hồi kho tổng đã được ghi nhận.'
                )

            if not record.warehouse_feedback or not record.warehouse_feedback.strip():
                raise ValidationError(
                    'Vui lòng nhập nội dung phản hồi kho tổng.'
                )
            record.with_context(
                gs25_recording_feedback=True
            ).write({
                'warehouse_feedback_date': fields.Datetime.now(),
                'warehouse_feedback_recorded': True,
            })

            record.message_post(
                body='Đã ghi nhận phản hồi kho tổng (mô phỏng).'
            )
    def write(self, vals):
        protected_fields = {
            'warehouse_feedback',
            'warehouse_feedback_date',
            'warehouse_feedback_recorded',
        }

        if 'warehouse_feedback' in vals:
            for record in self:
                if record.warehouse_feedback_recorded:
                    raise ValidationError(
                        'Không thể chỉnh sửa phản hồi kho tổng đã ghi nhận.'
                    )

        if protected_fields.intersection(vals):
            for record in self:
                if record.warehouse_feedback_recorded:
                    if (
                        'warehouse_feedback_date' in vals
                        or 'warehouse_feedback_recorded' in vals
                    ):
                        raise ValidationError(
                            'Không thể thay đổi thông tin phản hồi đã chốt.'
                        )

        return super().write(vals)