from math import isclose, isfinite

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools.float_utils import float_compare


def _check_quantity(quantity, uom):
    if not isinstance(quantity, (int, float)) or not isfinite(quantity) or quantity < 0 or not isclose(
        quantity, uom.round(quantity), rel_tol=0, abs_tol=uom.rounding * 1e-7,
    ):
        raise ValidationError("Số lượng phải không âm và đúng độ làm tròn của đơn vị tính.")


class ReceivingDispatchAllocation(models.Model):
    _name = "gs25.receiving.dispatch.allocation"
    _description = "Phân bổ lượng xuất cho phiếu tiếp nhận"
    _log_access = False

    source_move_line_id = fields.Many2one("stock.move.line", required=True, ondelete="restrict")
    allocated_qty = fields.Float(digits="Product Unit", required=True)

    _unique_source = models.Constraint("UNIQUE(source_move_line_id)", "Dòng xuất chỉ có một tổng phân bổ.")

    @api.model
    def _gs25_lock_allocations(self, source_lines):
        # UPSERT tạo phiên bản dòng để giao dịch có snapshot cũ được Odoo thử lại.
        allocations = {}
        for line in source_lines.sorted("id"):
            self.env.cr.execute("""
                INSERT INTO gs25_receiving_dispatch_allocation (source_move_line_id, allocated_qty)
                VALUES (%s, 0)
                ON CONFLICT (source_move_line_id) DO UPDATE
                SET allocated_qty = gs25_receiving_dispatch_allocation.allocated_qty
                RETURNING allocated_qty
            """, (line.id,))
            allocations[line.id] = self.env.cr.fetchone()[0]
        return allocations

    @api.model
    def _gs25_save_allocations(self, allocations):
        self.env.cr.executemany(
            "UPDATE gs25_receiving_dispatch_allocation SET allocated_qty = %s WHERE source_move_line_id = %s",
            [(quantity, source_id) for source_id, quantity in allocations.items()],
        )


class ReceivingCountLine(models.Model):
    _name = "gs25.receiving.count.line"
    _description = "Dòng kiểm đếm GS25"

    @api.depends("actual_product_id.display_name", "expected_product_id.display_name", "picking_id.name")
    def _compute_display_name(self):
        for line in self:
            product = line.actual_product_id or line.expected_product_id
            line.display_name = " · ".join(filter(None, (product.display_name, line.picking_id.name))) or "Dòng kiểm đếm"
    _order = "picking_id, revision desc, id"
    _check_company_auto = True

    picking_id = fields.Many2one("stock.picking", required=True, ondelete="restrict", index=True, string="Phiếu tiếp nhận")
    company_id = fields.Many2one(related="picking_id.company_id", store=True)
    revision = fields.Integer(readonly=True, required=True, string="Lần kiểm đếm")
    receipt_move_id = fields.Many2one("stock.move", readonly=True, ondelete="restrict", string="Dòng nhập")
    source_move_line_id = fields.Many2one("stock.move.line", readonly=True, ondelete="restrict", string="Dòng xuất")
    dispatch_id = fields.Many2one(related="source_move_line_id.picking_id", string="Phiếu xuất")
    source_lot_id = fields.Many2one("stock.lot", readonly=True, ondelete="restrict", string="Lô kho tổng xuất")
    source_expiration = fields.Datetime(readonly=True, string="HSD tại lúc tiếp nhận")
    expected_product_id = fields.Many2one("product.product", readonly=True, ondelete="restrict", string="Sản phẩm dự kiến")
    expected_product_code = fields.Char(related="expected_product_id.default_code", string="Mã sản phẩm")
    actual_product_id = fields.Many2one("product.product", required=True, check_company=True, ondelete="restrict", string="Sản phẩm thực nhận")
    uom_id = fields.Many2one("uom.uom", readonly=True, required=True, ondelete="restrict", string="Đơn vị thực nhận")
    expected_uom_id = fields.Many2one("uom.uom", readonly=True, ondelete="restrict", string="Đơn vị dự kiến")
    ordered_qty = fields.Float(readonly=True, digits="Product Unit", string="Số lượng đã đặt trên DX")
    shipped_qty = fields.Float(readonly=True, digits="Product Unit", string="DW xuất theo chứng từ chuyến")
    counted_qty = fields.Float(digits="Product Unit", string="Số lượng thực đếm")
    dx_unshipped_qty = fields.Float(compute="_compute_dx_unshipped_qty", digits="Product Unit",
                                   string="Lượng DX chưa bàn giao")
    is_counted = fields.Boolean(default=False, string="Đã kiểm đếm")
    note = fields.Text(string="Ghi chú")
    difference_qty = fields.Float(compute="_compute_difference", store=True, digits="Product Unit", string="Chênh lệch")
    result = fields.Selection([
        ("pending", "Chưa đếm"), ("matched", "Khớp"), ("shortage", "Thiếu"),
        ("excess", "Thừa"), ("wrong", "Sai sản phẩm"), ("extra", "Ngoài danh sách"),
        ("not_received", "Ngoài danh sách, không thực nhận"),
    ], compute="_compute_difference", store=True, string="Kết quả")
    counted_by = fields.Many2one("res.users", readonly=True, copy=False, string="Người xác nhận")
    counted_at = fields.Datetime(readonly=True, copy=False, string="Ngày xác nhận")
    can_edit = fields.Boolean(compute="_compute_can_edit")

    @api.depends("ordered_qty", "receipt_move_id.gs25_proposal_line_id",
                 "receipt_move_id.gs25_proposal_line_id.move_ids.state",
                 "receipt_move_id.gs25_proposal_line_id.move_ids.move_line_ids.quantity")
    def _compute_dx_unshipped_qty(self):
        for line in self:
            line.dx_unshipped_qty = 0
            ordered = line.sudo().receipt_move_id.gs25_proposal_line_id
            if not ordered or ordered.proposal_id.company_id != line.company_id:
                continue
            dw = ordered.proposal_id.company_id._gs25_get_central_warehouse()
            dispatches = ordered.move_ids.filtered(
                lambda move: move.state == "done" and move.picking_type_id == dw.out_type_id
                and move.location_dest_id.usage == "transit" and not move.picking_id.gs25_resolution_kind
            )
            shipped = sum(dispatches.move_line_ids.mapped("quantity_product_uom"))
            unit = line.expected_uom_id
            balance = ordered.uom_id._compute_quantity(ordered.approved_qty, unit, round=False)
            shipped = ordered.product_id.uom_id._compute_quantity(shipped, unit, round=False)
            line.dx_unshipped_qty = max(0.0, unit.round(balance - shipped))

    @api.depends("is_counted", "expected_product_id", "actual_product_id", "counted_qty", "shipped_qty", "uom_id")
    def _compute_difference(self):
        for line in self:
            line.difference_qty = line.counted_qty - line.shipped_qty if line.is_counted else 0
            if not line.is_counted:
                line.result = "pending"
            elif not line.expected_product_id:
                line.result = "extra" if line.counted_qty else "not_received"
            elif line.actual_product_id != line.expected_product_id:
                # Không trừ số lượng của hai sản phẩm có thể khác đơn vị.
                line.difference_qty = -line.shipped_qty
                line.result = "wrong"
            else:
                comparison = float_compare(line.counted_qty, line.shipped_qty, precision_rounding=line.uom_id.rounding)
                line.result = "shortage" if comparison < 0 else "excess" if comparison > 0 else "matched"

    def _gs25_is_open(self):
        self.ensure_one()
        picking = self.picking_id
        return (
            picking.gs25_received_at and picking.state not in ("done", "cancel")
            and picking.gs25_count_state != "confirmed" and self.revision == picking.gs25_count_revision
        )

    @api.depends("revision", "picking_id.gs25_received_at", "picking_id.state",
                 "picking_id.gs25_count_revision", "picking_id.gs25_count_state")
    @api.depends_context("uid")
    def _compute_can_edit(self):
        for line in self:
            line.can_edit = line._gs25_is_open() and self.env.user.has_group("gs25_receiving.group_receiving_user")

    def _gs25_check_count_quantities(self):
        for line in self:
            _check_quantity(line.counted_qty, line.uom_id)
            if line.expected_product_id and line.actual_product_id != line.expected_product_id and not line.counted_qty:
                raise ValidationError("Nếu không nhận được hàng, hãy giữ sản phẩm dự kiến và ghi nhận số lượng 0.")

    @api.model_create_multi
    def create(self, vals_list):
        allowed = {"picking_id", "actual_product_id", "counted_qty", "is_counted", "note"}
        defaults = self.default_get(list(allowed))
        pickings = self.env["stock.picking"]
        prepared = []
        for vals in vals_list:
            if vals.keys() - allowed:
                raise AccessError("Không được nhập dữ liệu xuất hoặc phiên bản kiểm đếm.")
            values = dict(defaults, **vals)
            picking = self.env["stock.picking"].browse(values.get("picking_id")).exists()
            product = self.env["product.product"].browse(values.get("actual_product_id")).exists()
            if not picking or not product:
                raise ValidationError("Cần chọn phiếu tiếp nhận và sản phẩm thực nhận.")
            if "counted_qty" in values:
                _check_quantity(values["counted_qty"], product.uom_id)
            pickings |= picking
            prepared.append((picking, product, values))
        pickings._gs25_lock_receiving()
        if any(not p.gs25_received_at or p.gs25_count_state == "confirmed" for p in pickings):
            raise ValidationError("Chỉ thêm hàng ngoài danh sách vào lần kiểm đếm đang mở.")
        # Ghi đầy đủ mặc định kỹ thuật để context RPC không thể đưa dữ liệu nguồn vào.
        clean = self.with_context({key: value for key, value in self.env.context.items()
                                   if not key.startswith("default_")})
        records = super(ReceivingCountLine, clean).create([
            dict(values, uom_id=product.uom_id.id, revision=picking.gs25_count_revision,
                 receipt_move_id=False, source_move_line_id=False, source_lot_id=False, source_expiration=False,
                 expected_product_id=False, expected_uom_id=False, ordered_qty=0, shipped_qty=0,
                 counted_by=False, counted_at=False)
            for picking, product, values in prepared
        ])
        records._gs25_check_count_quantities()
        pickings._gs25_write_receipt({"write_date": fields.Datetime.now()})
        return records

    @api.model
    def _gs25_create_snapshot(self, vals_list):
        clean = self.with_context({key: value for key, value in self.env.context.items()
                                   if not key.startswith("default_")})
        return super(ReceivingCountLine, clean).create([
            dict(vals, expected_uom_id=self.env["product.product"].browse(vals["expected_product_id"]).uom_id.id,
                 uom_id=self.env["product.product"].browse(vals["actual_product_id"]).uom_id.id,
                 is_counted=False, counted_qty=0)
            for vals in vals_list
        ])

    def _gs25_stamp_count(self):
        return super(ReceivingCountLine, self.sudo()).write({
            "counted_by": self.env.uid, "counted_at": fields.Datetime.now(),
        })

    def _gs25_copy_revision(self, revision):
        return super().create(self.copy_data({
            "revision": revision, "counted_qty": 0, "is_counted": False,
        }))

    def write(self, vals):
        if vals.keys() - {"actual_product_id", "counted_qty", "is_counted", "note"}:
            raise AccessError("Không được sửa dữ liệu nguồn, lịch sử hoặc người xác nhận.")
        self.check_access("write")
        pickings = self.picking_id
        pickings._gs25_lock_receiving()
        self.invalidate_recordset()
        if any(not line._gs25_is_open() for line in self):
            raise ValidationError("Lần kiểm đếm đã khóa.")
        if "actual_product_id" in vals:
            vals = dict(vals, uom_id=self.env["product.product"].browse(vals["actual_product_id"]).uom_id.id)
        if "counted_qty" in vals:
            for line in self:
                uom = self.env["uom.uom"].browse(vals["uom_id"]) if "uom_id" in vals else line.uom_id
                _check_quantity(vals["counted_qty"], uom)
        result = super().write(vals)
        self._gs25_check_count_quantities()
        if vals.keys() & {"actual_product_id", "counted_qty", "is_counted"}:
            for picking in pickings:
                if picking._gs25_current_quality().count_line_id & self:
                    picking._gs25_write_receipt({
                        "gs25_quality_state": "recheck", "gs25_quality_revision": picking.gs25_quality_revision + 1,
                    })
                    picking._gs25_receiving_log("Kết quả chất lượng cần cập nhật vì số liệu kiểm đếm thay đổi.")
        pickings._gs25_write_receipt({"write_date": fields.Datetime.now()})
        return result

    def unlink(self):
        self.check_access("unlink")
        pickings = self.picking_id
        pickings._gs25_lock_receiving()
        if any(line.expected_product_id or not line._gs25_is_open() for line in self):
            raise AccessError("Chỉ xóa được dòng ngoài danh sách trong lần kiểm đếm đang mở.")
        if self.env["gs25.receiving.quality.line"].search_count([("count_line_id", "in", self.ids)], limit=1):
            raise ValidationError("Dòng đã có lịch sử chất lượng. Hãy giữ dòng và kiểm tra lại dữ liệu.")
        result = super().unlink()
        pickings._gs25_write_receipt({"write_date": fields.Datetime.now()})
        return result


class ReceivingQualityLine(models.Model):
    _name = "gs25.receiving.quality.line"
    _description = "Dòng kiểm tra chất lượng GS25"
    _order = "picking_id, revision desc, id"

    @api.depends("product_id.display_name", "picking_id.name")
    def _compute_display_name(self):
        for line in self:
            line.display_name = " · ".join(filter(None, (line.product_id.display_name, line.picking_id.name))) or "Dòng kiểm tra chất lượng"

    count_line_id = fields.Many2one("gs25.receiving.count.line", required=True, ondelete="restrict", string="Dòng kiểm đếm")
    picking_id = fields.Many2one(related="count_line_id.picking_id", store=True, index=True, string="Phiếu tiếp nhận")
    company_id = fields.Many2one(related="count_line_id.company_id", store=True)
    revision = fields.Integer(readonly=True, required=True, string="Lần kiểm tra")
    product_id = fields.Many2one(related="count_line_id.actual_product_id", string="Sản phẩm")
    uom_id = fields.Many2one(related="count_line_id.uom_id", string="Đơn vị")
    counted_qty = fields.Float(related="count_line_id.counted_qty", string="Số lượng thực nhận")
    lot_id = fields.Many2one(related="count_line_id.source_lot_id", string="Lô kho tổng xuất")
    lot_check = fields.Selection([
        ("pending", "Chưa xác minh"), ("match", "Khớp lô"), ("missing", "Thiếu lô"),
        ("wrong", "Sai lô"), ("na", "Không áp dụng"),
    ], default="pending", required=True, string="Xác minh lô")
    observed_lot = fields.Char(string="Mã lô quan sát")
    expiration_snapshot = fields.Datetime(readonly=True, string="HSD khi xác nhận")
    minimum_shelf_life_days = fields.Integer(readonly=True, string="Ngưỡng HSD áp dụng (ngày)")
    remaining_shelf_life_days = fields.Integer(readonly=True, string="HSD còn lại (ngày)")
    packaging = fields.Selection([("ok", "Đạt"), ("issue", "Có lỗi")], string="Bao bì")
    seal = fields.Selection([("ok", "Đạt"), ("issue", "Có lỗi"), ("na", "Không áp dụng")], string="Tem, niêm phong")
    condition = fields.Selection([("ok", "Đạt"), ("issue", "Có lỗi")], string="Tình trạng hàng")
    storage = fields.Selection([("ok", "Đạt"), ("issue", "Có lỗi"), ("na", "Không áp dụng")], string="Điều kiện bảo quản")
    accepted_qty = fields.Float(digits="Product Unit", string="Số lượng đạt")
    rejected_qty = fields.Float(digits="Product Unit", string="Số lượng không đạt hoặc chờ xác minh")
    explicit_split = fields.Boolean(readonly=True)
    explicit_verification_qty = fields.Float(readonly=True, digits="Product Unit")
    failed_qty = fields.Float(compute="_compute_qc_quantity_split", readonly=False, digits="Product Unit", string="Không đạt")
    verification_qty = fields.Float(compute="_compute_qc_quantity_split", readonly=False, digits="Product Unit",
                                    string="Chờ xác minh")
    reason_ids = fields.Many2many("gs25.receiving.quality.reason", string="Nguyên nhân")
    reason_allocation_ids = fields.One2many("gs25.receiving.quality.reason.allocation", "quality_id",
                                           string="Phân bổ nguyên nhân")
    note = fields.Text(string="Ghi chú và bằng chứng quan sát")
    evidence_ids = fields.Many2many("ir.attachment", string="Tệp bằng chứng")
    checked_by = fields.Many2one("res.users", readonly=True, string="Người xác nhận")
    checked_at = fields.Datetime(readonly=True, string="Ngày xác nhận")
    result = fields.Selection([
        ("pending", "Chưa kiểm tra"), ("passed", "Đạt toàn bộ"), ("partial", "Đạt một phần"),
        ("failed", "Không đạt toàn bộ"),
    ], compute="_compute_result", string="Kết quả")
    result_display = fields.Selection([
        ("pending", "Chưa kiểm tra"), ("passed", "Đạt toàn bộ"), ("partial", "Đạt một phần"),
        ("failed", "Không đạt toàn bộ"), ("verification", "Chờ xác minh"),
    ], compute="_compute_result_display", string="Kết quả")
    can_edit = fields.Boolean(compute="_compute_can_edit")
    source_expiration = fields.Datetime(related="count_line_id.source_expiration", string="HSD lúc tiếp nhận")
    expiry_status = fields.Selection([
        ("ok", "Đủ điều kiện HSD"), ("expired", "Đã hết hạn"), ("short", "Dưới ngưỡng tiếp nhận"),
        ("missing", "Thiếu HSD"), ("different", "HSD khác lúc tiếp nhận"), ("na", "Không áp dụng"),
    ], compute="_compute_expiry_status", string="Điều kiện HSD")

    def _gs25_expiry_assessment(self, now):
        self.ensure_one()
        product, lot = self.product_id.sudo(), self.lot_id.sudo()
        expiry = lot.expiration_date
        threshold = product._gs25_receiving_minimum_days(self.company_id)
        today = fields.Date.context_today(self, timestamp=now)
        days = (fields.Date.context_today(self, timestamp=expiry) - today).days if expiry else 0
        if expiry and expiry <= now:
            status = "expired"
        elif (product.use_expiration_date or threshold) and not expiry:
            status = "missing"
        elif threshold and days < threshold:
            status = "short"
        elif expiry != self.source_expiration:
            status = "different"
        else:
            status = "ok" if expiry else "na"
        return status, expiry, threshold, days

    @api.depends("lot_id.expiration_date", "product_id.use_expiration_date", "source_expiration")
    def _compute_expiry_status(self):
        now = fields.Datetime.now()
        for line in self:
            line.expiry_status = line._gs25_expiry_assessment(now)[0]

    def _gs25_hold_kind(self):
        self.ensure_one()
        if self.lot_check in ("pending", "wrong", "missing") or self.count_line_id.result in ("wrong", "extra"):
            return "verify"
        return "rejected"

    @api.depends("rejected_qty", "lot_check", "count_line_id.result", "explicit_split", "explicit_verification_qty")
    def _compute_qc_quantity_split(self):
        for line in self:
            if line.explicit_split:
                pending = line.explicit_verification_qty
            else:
                pending = line.rejected_qty if line._gs25_hold_kind() == "verify" else 0
            line.verification_qty = pending
            line.failed_qty = line.uom_id.round(line.rejected_qty - pending) if line.uom_id else 0

    _unique_revision = models.Constraint(
        "UNIQUE(count_line_id, revision)", "Dòng đã có kết quả chất lượng trong lần kiểm tra này.",
    )

    @api.depends("checked_at", "accepted_qty", "rejected_qty")
    def _compute_result(self):
        for line in self:
            if not line.checked_at:
                line.result = "pending"
            elif not line.rejected_qty:
                line.result = "passed"
            else:
                line.result = "partial" if line.accepted_qty else "failed"

    @api.depends("result", "verification_qty", "failed_qty")
    def _compute_result_display(self):
        for line in self:
            line.result_display = "verification" if line.result == "failed" and not line.failed_qty else line.result

    def action_gs25_use_expected_lot(self):
        self.ensure_one()
        self.check_access("write")
        self.picking_id._gs25_lock_receiving()
        self.invalidate_recordset()
        if not self._gs25_is_open():
            raise ValidationError("Lần kiểm tra chất lượng đã khóa.")
        if not self.observed_lot and self.lot_id:
            self.write({"observed_lot": self.lot_id.name})
        return True

    def _gs25_is_open(self):
        self.ensure_one()
        picking = self.picking_id
        return (
            picking.gs25_received_at and picking.state not in ("done", "cancel")
            and picking.gs25_quality_state != "confirmed"
            and self.revision == picking.gs25_quality_revision
            and self.count_line_id.revision == picking.gs25_count_revision
        )

    @api.depends("revision", "count_line_id.revision", "picking_id.state", "picking_id.gs25_received_at",
                 "picking_id.gs25_count_revision", "picking_id.gs25_quality_revision", "picking_id.gs25_quality_state")
    @api.depends_context("uid")
    def _compute_can_edit(self):
        for line in self:
            line.can_edit = line._gs25_is_open() and self.env.user.has_group("gs25_receiving.group_receiving_user")

    @api.model
    def _gs25_quality_fields(self):
        return {"lot_check", "observed_lot", "packaging", "seal", "condition", "storage",
                "accepted_qty", "rejected_qty", "failed_qty", "verification_qty", "reason_ids",
                "reason_allocation_ids", "note", "evidence_ids"}

    def _gs25_split_quality_values(self, vals, unit):
        if not {"failed_qty", "verification_qty"}.intersection(vals):
            return vals
        if "rejected_qty" in vals:
            raise ValidationError("Nhập riêng lượng không đạt và chờ xác minh.")
        vals = dict(vals)
        failed = vals.pop("failed_qty", self.failed_qty if self else 0)
        pending = vals.pop("verification_qty", self.verification_qty if self else 0)
        _check_quantity(failed, unit)
        _check_quantity(pending, unit)
        return dict(vals, rejected_qty=unit.round(failed + pending), explicit_split=True,
                    explicit_verification_qty=pending)

    def _gs25_check_quality_evidence(self):
        for line in self:
            files = line.evidence_ids
            files.check_access("read")
            if any(file.res_model != self._name or file.res_id != line.id or file.public
                   or file.access_token or file.type != "binary" for file in files):
                raise AccessError("Chỉ đính kèm tệp riêng đã tải lên cho dòng QC hiện tại.")

    def _gs25_check_quality_quantities(self):
        for line in self:
            _check_quantity(line.accepted_qty, line.uom_id)
            _check_quantity(line.rejected_qty, line.uom_id)
            _check_quantity(line.failed_qty, line.uom_id)
            _check_quantity(line.verification_qty, line.uom_id)
            if float_compare(line.accepted_qty + line.rejected_qty, line.counted_qty,
                             precision_rounding=line.uom_id.rounding) > 0:
                raise ValidationError("Tổng phân loại vượt số lượng thực nhận theo lô.")

    @api.model_create_multi
    def create(self, vals_list):
        allowed = self._gs25_quality_fields() | {"count_line_id"}
        defaults = self.default_get(list(allowed))
        counts = self.env["gs25.receiving.count.line"]
        prepared = []
        for vals in vals_list:
            if vals.keys() - allowed:
                raise AccessError("Không được ghi trực tiếp kết quả xác nhận chất lượng.")
            values = dict(defaults, **vals)
            count = counts.browse(values.get("count_line_id")).exists()
            if not count:
                raise ValidationError("Cần chọn dòng kiểm đếm.")
            if {"failed_qty", "verification_qty"}.intersection(vals) and "rejected_qty" not in vals:
                values.pop("rejected_qty", None)
            for key in {"failed_qty", "verification_qty"} - vals.keys():
                values.pop(key, None)
            values = self._gs25_split_quality_values(values, count.uom_id)
            if values.get("evidence_ids") or values.get("reason_allocation_ids"):
                raise AccessError("Hãy lưu dòng QC trước khi bổ sung tệp hoặc phân bổ nguyên nhân.")
            for name in values.keys() & {"accepted_qty", "rejected_qty"}:
                _check_quantity(values[name], count.uom_id)
            counts |= count
            prepared.append((count, values))
        counts.check_access("read")
        pickings = counts.picking_id
        pickings._gs25_lock_receiving()
        if any(
            not c.is_counted or not c.counted_qty or c.revision != c.picking_id.gs25_count_revision
            or c.picking_id.gs25_quality_state == "confirmed" for c in counts
        ):
            raise ValidationError("Chỉ lập kiểm tra cho hàng đã đếm dương trong lần hiện hành.")
        clean = self.with_context({key: value for key, value in self.env.context.items()
                                   if not key.startswith("default_")})
        records = super(ReceivingQualityLine, clean).create([
            dict(vals, count_line_id=count.id, revision=count.picking_id.gs25_quality_revision, checked_by=False,
                 checked_at=False, expiration_snapshot=False, minimum_shelf_life_days=0, remaining_shelf_life_days=0)
            for count, vals in prepared
        ])
        records._gs25_check_quality_quantities()
        pickings._gs25_write_receipt({"write_date": fields.Datetime.now()})
        return records

    def write(self, vals):
        if vals.keys() - self._gs25_quality_fields():
            raise AccessError("Không được sửa dữ liệu nguồn hoặc lịch sử xác nhận chất lượng.")
        self.check_access("write")
        pickings = self.picking_id
        pickings._gs25_lock_receiving()
        self.invalidate_recordset()
        if any(not line._gs25_is_open() for line in self):
            raise ValidationError("Lần kiểm tra chất lượng đã khóa.")
        if {"failed_qty", "verification_qty"}.intersection(vals) or "evidence_ids" in vals:
            self.ensure_one()
        if "evidence_ids" in vals and any(
            command[0] not in (Command.LINK, Command.UNLINK, Command.CLEAR, Command.SET)
            for command in vals["evidence_ids"]
        ):
            raise AccessError("Hãy dùng trường tải lên để bổ sung bằng chứng QC.")
        vals = self._gs25_split_quality_values(vals, self.uom_id) if len(self) == 1 else vals
        for line in self:
            for name in vals.keys() & {"accepted_qty", "rejected_qty"}:
                _check_quantity(vals[name], line.uom_id)
        with self.env.cr.savepoint():
            result = super().write(vals)
            self._gs25_check_quality_quantities()
            self.reason_allocation_ids._gs25_check_totals()
            if "evidence_ids" in vals:
                self._gs25_check_quality_evidence()
        pickings._gs25_write_receipt({"write_date": fields.Datetime.now()})
        return result

    def unlink(self):
        raise AccessError("Không xóa kết quả kiểm tra. Hãy yêu cầu kiểm tra lại nếu cần.")

    def _gs25_write_posted_stock(self, vals):
        return super(ReceivingQualityLine, self).write(vals)

    def _gs25_quality_confirmation_values(self, now):
        self.ensure_one()
        line = self
        count = line.count_line_id
        product = line.product_id.sudo()
        lot = line.lot_id.sudo()
        status, expiry, threshold, days = line._gs25_expiry_assessment(now)
        if line.explicit_split and line._gs25_hold_kind() == "verify" and line.failed_qty:
            raise ValidationError("Lô chưa xác minh được phải đưa toàn bộ lượng ngoại lệ vào nhóm chờ xác minh.")
        if not all((line.packaging, line.seal, line.condition, line.storage)):
            raise ValidationError("Cần kiểm tra bao bì, niêm phong, tình trạng và điều kiện bảo quản.")
        if not line.accepted_qty and not line.rejected_qty:
            raise ValidationError("Dòng chất lượng phải phân loại số lượng thực nhận lớn hơn 0.")
        automatic = ("expiry" if status in ("expired", "short", "missing", "different")
                     else "lot" if line._gs25_hold_kind() == "verify" else False)
        reasons = line.reason_ids | line.reason_allocation_ids.reason_id
        if automatic and line.rejected_qty:
            reasons |= self.env.ref("gs25_receiving.quality_reason_" + automatic)
        if line.rejected_qty and not reasons:
            raise ValidationError("Cần chọn nguyên nhân cho lượng không đạt hoặc chưa xác minh.")
        if line.reason_allocation_ids:
            line.reason_allocation_ids._gs25_check_totals(require_match=True)
        if "issue" in (line.packaging, line.seal, line.condition, line.storage) and not line.rejected_qty:
            raise ValidationError("Tiêu chí có lỗi phải đi cùng lượng không đạt.")
        if line.lot_check in ("missing", "wrong", "pending") and not (line.note or line.observed_lot or line.evidence_ids):
            raise ValidationError("Cần ghi nhận thông tin quan sát hoặc bằng chứng xác minh lô.")
        if line.accepted_qty:
            if count.result in ("wrong", "extra"):
                raise ValidationError("Hàng giao sai hoặc ngoài danh sách phải chờ xác minh.")
            if lot or product.tracking != "none" or product.use_expiration_date:
                if line.lot_check != "match" or not lot or lot.product_id != product:
                    raise ValidationError("Chỉ chấp nhận hàng có lô nguồn được xác minh.")
            elif line.lot_check != "na":
                raise ValidationError("Cần xác nhận kiểm tra lô không áp dụng cho sản phẩm này.")
            if status == "expired":
                raise ValidationError("Hàng hết hạn không được đánh dấu đạt.")
            if status in ("missing", "short"):
                raise ValidationError("Hàng thiếu HSD hoặc dưới ngưỡng tiếp nhận không được đánh dấu đạt.")
            if status == "different":
                raise ValidationError("HSD đã thay đổi so với lúc tiếp nhận. Giữ hàng chờ xác minh.")
            if line.observed_lot and lot and line.observed_lot.strip() != lot.name:
                raise ValidationError("Mã lô quan sát khác lô chứng từ. Không được ghi hàng đạt.")
        return {
            "checked_by": self.env.uid, "checked_at": now, "expiration_snapshot": expiry,
            "minimum_shelf_life_days": threshold, "remaining_shelf_life_days": days,
            "reason_ids": [Command.set(reasons.ids)],
        }

    def _gs25_quality_ready_to_confirm(self, now):
        self.ensure_one()
        try:
            self._gs25_check_quality_quantities()
            self._gs25_quality_confirmation_values(now)
        except (AccessError, ValidationError):
            return False
        return True

    def _gs25_validate_and_stamp_quality(self):
        now = fields.Datetime.now()
        self._gs25_check_quality_quantities()
        for line in self:
            values = line._gs25_quality_confirmation_values(now)
            super(ReceivingQualityLine, line.sudo()).write(values)


class QualityReasonAllocation(models.Model):
    _name = "gs25.receiving.quality.reason.allocation"
    _description = "Phân bổ nguyên nhân kiểm tra chất lượng GS25"
    _rec_name = "reason_id"

    quality_id = fields.Many2one("gs25.receiving.quality.line", required=True, ondelete="restrict", index=True)
    company_id = fields.Many2one(related="quality_id.company_id", store=True)
    bucket = fields.Selection([("rejected", "Không đạt"), ("verify", "Chờ xác minh")],
                              required=True, string="Nhóm kết quả")
    reason_id = fields.Many2one("gs25.receiving.quality.reason", required=True, ondelete="restrict", string="Nguyên nhân")
    quantity = fields.Float(required=True, digits="Product Unit", string="Số lượng")

    _one_reason = models.Constraint("UNIQUE(quality_id, bucket, reason_id)", "Nguyên nhân đã có trong nhóm này.")

    def _gs25_lock_parent(self, qualities):
        qualities.check_access("write")
        qualities.picking_id._gs25_lock_receiving()
        qualities.invalidate_recordset()
        if any(not quality._gs25_is_open() for quality in qualities):
            raise ValidationError("Lần QC đã khóa, không được sửa phân bổ nguyên nhân.")

    def _gs25_check_totals(self, require_match=False):
        for quality in self.quality_id:
            for bucket, limit in (("rejected", quality.failed_qty), ("verify", quality.verification_qty)):
                rows = quality.reason_allocation_ids.filtered(lambda row: row.bucket == bucket)
                for row in rows:
                    _check_quantity(row.quantity, quality.uom_id)
                    if quality.uom_id.compare(row.quantity, 0) <= 0:
                        raise ValidationError("Lượng giải trình phải lớn hơn 0.")
                difference = quality.uom_id.compare(sum(rows.mapped("quantity")), limit)
                if difference > 0 or (require_match and rows and difference):
                    raise ValidationError("Tổng lượng theo nguyên nhân phải khớp nhóm QC và không được tính trùng.")

    @api.model_create_multi
    def create(self, vals_list):
        defaults = self.default_get(["quality_id"])
        qualities = self.env["gs25.receiving.quality.line"].browse([
            vals.get("quality_id", defaults.get("quality_id")) for vals in vals_list
        ]).exists()
        self._gs25_lock_parent(qualities)
        with self.env.cr.savepoint():
            rows = super().create(vals_list)
            rows._gs25_check_totals()
        return rows

    def write(self, vals):
        if "quality_id" in vals:
            raise AccessError("Không được chuyển phân bổ sang dòng QC khác.")
        self._gs25_lock_parent(self.quality_id)
        with self.env.cr.savepoint():
            result = super().write(vals)
            self._gs25_check_totals()
        return result

    def unlink(self):
        self._gs25_lock_parent(self.quality_id)
        return super().unlink()
