
from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import float_compare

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

    accepted_qty = fields.Float(
        string='Số lượng hàng đạt',
        compute='_compute_accepted_qty',
    )

    quality_transfer_picking_id = fields.Many2one(
        'stock.picking',
        string='Phiếu chuyển hàng đạt',
        readonly=True,
        copy=False,
    )

    quarantine_transfer_picking_id = fields.Many2one(
        'stock.picking',
        string='Phiếu chuyển hàng cách ly',
        readonly=True,
        copy=False,
    )
    shelf_transfer_picking_id = fields.Many2one(
        'stock.picking',
        string='Phiếu bổ sung hàng lên kệ',
        readonly=True,
        copy=False,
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
    @api.depends('received_qty', 'rejected_qty')
    def _compute_accepted_qty(self):
        for record in self:
            record.accepted_qty = max(
                record.received_qty - record.rejected_qty,
                0.0,
            )
    @api.constrains(
        'rejected_qty',
        'received_qty',
        'quality_status',
        'rejection_reason',
        'packaging_status',
        'expiration_date',
    )
    def _check_rejected_qty(self):
        for record in self:
            if record.rejected_qty < 0:
                raise ValidationError(
                    'Số lượng không đạt không được âm.'
                )

            if record.rejected_qty > record.received_qty:
                raise ValidationError(
                    'Số lượng không đạt không được lớn hơn '
                    'số lượng thực nhận.'
                )

            if record.quality_status == 'failed':
                if record.rejected_qty <= 0:
                    raise ValidationError(
                        'Hàng không đạt phải có số lượng '
                        'không đạt lớn hơn 0.'
                    )

                if (
                    not record.rejection_reason
                    or not record.rejection_reason.strip()
                ):
                    raise ValidationError(
                        'Vui lòng nhập lý do hàng không đạt.'
                    )

            if record.quality_status == 'passed':
                if record.rejected_qty:
                    raise ValidationError(
                        'Hàng đạt không được có số lượng không đạt.'
                    )

                if record.packaging_status == 'damaged':
                    raise ValidationError(
                        'Bao bì hư hỏng không thể đánh dấu Đạt. '
                        'Vui lòng kiểm tra và phân loại hàng.'
                    )

                if (
                    record.expiration_date
                    and record.expiration_date
                    < fields.Date.context_today(record)
                ):
                    raise ValidationError(
                        'Hàng đã hết hạn sử dụng '
                        'không thể đánh dấu Đạt.'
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
        self.ensure_one()

        if self.handling_state != 'approved':
            raise ValidationError(
                'Hồ sơ phải được quản lý xác nhận trước.'
            )

        if self.warehouse_feedback_recorded:
            raise ValidationError(
                'Phản hồi kho tổng đã được ghi nhận.'
            )

        if (
            not self.warehouse_feedback
            or not self.warehouse_feedback.strip()
        ):
            raise ValidationError(
                'Vui lòng nhập nội dung phản hồi kho tổng.'
            )

        self.with_context(
            gs25_recording_feedback=True
        ).write({
            'warehouse_feedback_date': fields.Datetime.now(),
            'warehouse_feedback_recorded': True,
        })

        self.message_post(
            body='Đã ghi nhận phản hồi kho tổng (mô phỏng).'
        )

    def write(self, vals):
        protected_fields = {
            'warehouse_feedback',
            'warehouse_feedback_date',
            'warehouse_feedback_recorded',
        }

        if protected_fields.intersection(vals):
            for record in self:
                if record.warehouse_feedback_recorded:
                    raise ValidationError(
                        'Phản hồi kho tổng đã được chốt, '
                        'không thể chỉnh sửa.'
                    )

            if (
                'warehouse_feedback_date' in vals
                or 'warehouse_feedback_recorded' in vals
            ):
                if not self.env.context.get(
                    'gs25_recording_feedback'
                ):
                    raise ValidationError(
                        'Chỉ được chốt phản hồi bằng nút '
                        'Ghi nhận phản hồi.'
                    )

                if (
                    vals.get('warehouse_feedback_recorded') is not True
                    or not vals.get('warehouse_feedback_date')
                ):
                    raise ValidationError(
                        'Thông tin chốt phản hồi không hợp lệ.'
                    )

                for record in self:
                    if record.handling_state != 'approved':
                        raise ValidationError(
                            'Hồ sơ chưa được quản lý xác nhận.'
                        )

                    if (
                        not record.warehouse_feedback
                        or not record.warehouse_feedback.strip()
                    ):
                        raise ValidationError(
                            'Nội dung phản hồi không được để trống.'
                        )
        quality_fields = {
            'picking_id',
            'move_id',
            'quality_status',
            'rejected_qty',
            'rejection_reason',
            'packaging_status',
            'lot_code',
            'expiration_date',
        }

        if quality_fields.intersection(vals):
            for record in self:
                if (
                    record.quality_transfer_picking_id
                    or record.quarantine_transfer_picking_id
                    or record.shelf_transfer_picking_id
                ):
                    raise ValidationError(
                        'Đã tạo phiếu phân loại tồn kho. '
                        'Không thể thay đổi thông tin kiểm tra chất lượng.'
                    )

        return super().write(vals)
    def action_create_quality_transfers(self):
        self.ensure_one()

        if self.picking_id.picking_type_code != 'incoming':
            raise ValidationError(
                'Chỉ áp dụng cho phiếu nhập kho.'
            )

        if self.picking_id.state != 'done':
            raise ValidationError(
                'Phiếu nhập kho phải hoàn tất trước khi phân loại tồn kho.'
            )

        if self.quality_status == 'pending':
            raise ValidationError(
                'Vui lòng hoàn tất kiểm tra chất lượng.'
            )

        if (
            self.quality_status == 'failed'
            and self.handling_state != 'approved'
        ):
            raise ValidationError(
                'Hàng không đạt phải được quản lý phê duyệt.'
            )

        if (
            self.quality_transfer_picking_id
            or self.quarantine_transfer_picking_id
        ):
            raise ValidationError(
                'Đã tạo phiếu phân loại tồn kho cho hồ sơ này.'
            )

        source = self.picking_id.location_dest_id

        if source.usage != 'internal':
            raise ValidationError(
                'Vị trí nhận hàng phải là vị trí kho nội bộ.'
            )

        warehouse = self.picking_id.picking_type_id.warehouse_id
        internal_type = warehouse.int_type_id

        if not internal_type:
            raise ValidationError(
                'Kho chưa cấu hình loại hoạt động chuyển kho nội bộ.'
            )

        transfers = []

        destinations = [
            (
                self.accepted_qty,
                'gs25_receiving.gs25_location_quality',
                'quality_transfer_picking_id',
                'Hàng đạt',
            ),
            (
                self.rejected_qty,
                'gs25_receiving.gs25_location_quarantine',
                'quarantine_transfer_picking_id',
                'Hàng cách ly',
            ),
        ]

        for quantity, xml_id, field_name, label in destinations:
            if quantity <= 0:
                continue

            destination = self.env.ref(xml_id)

            if source == destination:
                raise ValidationError(
                    'Vị trí nguồn và đích không được trùng nhau.'
                )

            transfer = self.env['stock.picking'].create({
                'picking_type_id': internal_type.id,
                'location_id': source.id,
                'location_dest_id': destination.id,
                'origin': '%s - %s' % (
                    self.picking_id.name,
                    label,
                ),
            })

            self.env['stock.move'].create({
                'name': self.product_id.display_name,
                'picking_id': transfer.id,
                'product_id': self.product_id.id,
                'product_uom_qty': quantity,
                'product_uom': self.move_id.product_uom.id,
                'location_id': source.id,
                'location_dest_id': destination.id,
            })

            self[field_name] = transfer.id
            transfers.append(transfer.id)

        return {
            'type': 'ir.actions.act_window',
            'name': 'Phiếu phân loại tồn kho GS25',
            'res_model': 'stock.picking',
            'view_mode': 'list,form',
            'domain': [('id', 'in', transfers)],
        }
    def action_create_shelf_transfer(self):
        self.ensure_one()

        if self.quality_status not in ('passed', 'failed'):
            raise ValidationError(
                'Hàng phải được kiểm tra chất lượng trước.'
            )

        if (
            self.quality_status == 'failed'
            and self.handling_state != 'approved'
        ):
            raise ValidationError(
                'Hàng không đạt phải được quản lý phê duyệt xử lý.'
            )

        if self.shelf_transfer_picking_id:
            raise ValidationError(
                'Đã tạo phiếu bổ sung hàng lên kệ.'
            )

        quality_transfer = self.quality_transfer_picking_id

        if not quality_transfer or quality_transfer.state != 'done':
            raise ValidationError(
                'Phải hoàn tất phiếu chuyển hàng đạt B16 trước.'
            )

        source = self.env.ref(
            'gs25_receiving.gs25_location_quality'
        )
        destination = self.env.ref(
            'gs25_receiving.gs25_location_shelf'
        )

        if quality_transfer.location_dest_id != source:
            raise ValidationError(
                'Phiếu B16 không chuyển hàng vào đúng khu hàng đạt.'
            )

        product_moves = quality_transfer.move_ids.filtered(
            lambda move:
                move.product_id == self.product_id
                and move.state == 'done'
                and move.location_dest_id == source
        )

        quantity = sum(
            product_moves.mapped('quantity')
        )

        rounding = self.move_id.product_uom.rounding

        if float_compare(
            quantity,
            0.0,
            precision_rounding=rounding,
        ) <= 0:
            raise ValidationError(
                'Phiếu B16 chưa ghi nhận số lượng hàng đạt thực tế.'
            )

        if float_compare(
            quantity,
            self.accepted_qty,
            precision_rounding=rounding,
        ) > 0:
            raise ValidationError(
                'Số lượng hoàn tất B16 vượt số lượng hàng đạt.'
            )

        available_qty = self.env['stock.quant']._get_available_quantity(
            self.product_id,
            source,
            strict=True,
        )

        if float_compare(
            available_qty,
            quantity,
            precision_rounding=rounding,
        ) < 0:
            raise ValidationError(
                'Tồn kho khả dụng tại khu hàng đạt '
                'không đủ để bổ sung lên kệ.'
            )

        warehouse = self.picking_id.picking_type_id.warehouse_id
        internal_type = warehouse.int_type_id

        if not internal_type:
            raise ValidationError(
                'Kho chưa có loại hoạt động chuyển kho nội bộ.'
            )

        transfer = self.env['stock.picking'].create({
            'picking_type_id': internal_type.id,
            'location_id': source.id,
            'location_dest_id': destination.id,
            'origin': '%s - B17 - Bổ sung kệ' % self.picking_id.name,
        })

        self.env['stock.move'].create({
            'name': self.product_id.display_name,
            'picking_id': transfer.id,
            'product_id': self.product_id.id,
            'product_uom_qty': quantity,
            'product_uom': self.move_id.product_uom.id,
            'location_id': source.id,
            'location_dest_id': destination.id,
        })

        self.shelf_transfer_picking_id = transfer.id

        return {
            'type': 'ir.actions.act_window',
            'name': 'Phiếu bổ sung hàng lên kệ GS25',
            'res_model': 'stock.picking',
            'view_mode': 'form',
            'res_id': transfer.id,
        }