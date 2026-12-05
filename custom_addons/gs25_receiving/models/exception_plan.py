from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools.float_utils import float_compare

from .receiving_line import _check_quantity


class ReceivingExceptionPlan(models.Model):
    _name = "gs25.receiving.exception.plan"
    _description = "Phương án xử lý ngoại lệ GS25"

    line_id = fields.Many2one("gs25.receiving.exception.line", required=True, index=True, ondelete="restrict",
                              string="Dòng ngoại lệ")
    case_id = fields.Many2one(related="line_id.exception_id", compute_sudo=False, string="Hồ sơ nguồn")
    product_id = fields.Many2one(related="line_id.product_id", compute_sudo=False, string="Sản phẩm")
    lot_id = fields.Many2one(related="line_id.lot_id", compute_sudo=False, string="Lô hàng")
    form_title = fields.Char(compute="_compute_form_title", string="Tên phương án")
    method = fields.Selection([
        ("return", "Trả kho tổng"), ("replace", "Giao hàng thay thế"), ("scrap", "Tiêu hủy"),
        ("recheck", "Kiểm tra lại"), ("release", "Giải phóng hàng chờ xác minh"),
        ("reconcile", "Đối soát sai lệch"), ("makeup", "Giao bù hàng thiếu"),
        ("hold", "Tiếp tục chờ xác minh"),
    ], required=True, string="Phương án")
    quantity = fields.Float(required=True, digits="Product Unit", string="Số lượng đề xuất")
    uom_id = fields.Many2one(related="line_id.uom_id", string="Đơn vị")
    note = fields.Text(string="Ghi chú")
    state = fields.Selection([
        ("proposed", "Đề xuất"), ("agreed", "Đã thống nhất"),
        ("executing", "Đang thực hiện"), ("executed", "Đã thực hiện"),
    ], default="proposed", required=True, readonly=True, string="Tiến độ")
    executed_qty = fields.Float(readonly=True, digits="Product Unit", string="Số lượng thực hiện")
    remaining_plan_qty = fields.Float(compute="_compute_remaining_plan_qty", digits="Product Unit",
                                      string="Số lượng còn phải xử lý")
    execution_picking_id = fields.Many2one("stock.picking", readonly=True, ondelete="restrict",
                                          string="Chứng từ thực hiện")

    @api.depends("method")
    @api.depends_context("lang")
    def _compute_display_name(self):
        labels = dict(self._fields["method"]._description_selection(self.env))
        for plan in self:
            plan.display_name = labels.get(plan.method, "Phương án xử lý")

    @api.depends("display_name", "product_id.default_code")
    @api.depends_context("lang")
    def _compute_form_title(self):
        for plan in self:
            plan.form_title = " · ".join(filter(None, (plan.display_name, plan.product_id.default_code)))

    @api.depends("quantity", "executed_qty", "uom_id.rounding")
    def _compute_remaining_plan_qty(self):
        for plan in self:
            remaining = max(plan.quantity - plan.executed_qty, 0)
            plan.remaining_plan_qty = plan.uom_id.round(remaining) if plan.uom_id else remaining

    def _gs25_check_totals(self):
        for line in self.line_id:
            rounding = line.uom_id.rounding
            if float_compare(sum(line.plan_ids.mapped("quantity")), line.quantity, precision_rounding=rounding) > 0:
                raise ValidationError("Tổng phân bổ phương án vượt số lượng ngoại lệ của dòng.")

    @api.model
    def _gs25_validate_proposal(self, line, method, quantity):
        if not line.can_plan:
            raise ValidationError("Chỉ quản lý được đề xuất phương án trên dòng hiện hành chưa chuyển DW.")
        _check_quantity(quantity, line.uom_id)
        if not quantity:
            raise ValidationError("Số lượng đề xuất phải lớn hơn 0.")
        if method == "makeup" and line.kind != "shortage":
            raise ValidationError("Chỉ đề xuất giao bù trên dòng thiếu hàng.")
        if line.kind == "shortage" and method not in ("makeup", "reconcile"):
            raise ValidationError("Dòng thiếu không có hàng vật lý để đề xuất xử lý.")
        if method == "release":
            lot_expiry = line.lot_id.sudo().expiration_date
            now = fields.Datetime.now()
            if line.hold_kind != "verify" or any(expiry and expiry <= now
                                                   for expiry in (line.expiration_snapshot, lot_expiry)):
                raise ValidationError("Chỉ đề xuất giải phóng hàng chờ xác minh còn hạn khi được kiểm chứng sau này.")

    @api.model_create_multi
    def create(self, vals_list):
        allowed = {"line_id", "method", "quantity", "note"}
        defaults = self.default_get(list(allowed))
        values = []
        lines = self.env["gs25.receiving.exception.line"]
        for vals in vals_list:
            if vals.keys() - allowed:
                raise AccessError("Chỉ lập đề xuất. Chứng từ và số lượng thực hiện do nghiệp vụ sau ghi nhận.")
            vals = dict(defaults, **vals)
            line = lines.browse(vals.get("line_id")).exists()
            if not line:
                raise ValidationError("Cần chọn dòng ngoại lệ.")
            lines |= line
            values.append(vals)
        lines.check_access("read")
        cases = lines.exception_id
        cases._gs25_lock(manager=True)
        lines.invalidate_recordset()
        for vals in values:
            self._gs25_validate_proposal(lines.browse(vals["line_id"]), vals.get("method"), vals.get("quantity", 0))
        records = super(ReceivingExceptionPlan, self.with_context({})).create(values)
        records._gs25_check_totals()
        cases._gs25_touch_receipt()
        for case in cases:
            case._gs25_log("Đã ghi nhận phương án đề xuất.")
        return records

    def write(self, vals):
        if vals.keys() - {"method", "quantity", "note"}:
            raise AccessError("Không được sửa trạng thái hay chứng từ thực hiện của phương án.")
        self.check_access("write")
        cases = self.line_id.exception_id
        cases._gs25_lock(manager=True)
        self.invalidate_recordset()
        for plan in self:
            self._gs25_validate_proposal(plan.line_id, vals.get("method", plan.method), vals.get("quantity", plan.quantity))
        result = super().write(vals)
        self._gs25_check_totals()
        cases._gs25_touch_receipt()
        for case in cases:
            case._gs25_log("Đã cập nhật phương án đề xuất.")
        return result

    def unlink(self):
        # Giữ dấu vết đề xuất ngay cả khi hồ sơ nguồn được mở lại.
        raise AccessError("Phương án đã lưu được giữ cùng lịch sử dòng ngoại lệ.")

    @api.model
    def _gs25_create_resolution(self, values):
        return super(ReceivingExceptionPlan, self.with_context({})).create(values)

    def _gs25_write_resolution(self, vals):
        return super().write(vals)


class ReceivingQuarantineConfig(models.Model):
    _name = "gs25.receiving.quarantine.config"
    _description = "Tham chiếu vị trí cách ly GS25"
    _check_company_auto = True
    _rec_name = "root_id"

    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company,
                                 string="Công ty")
    root_id = fields.Many2one("stock.location", required=True, ondelete="restrict", check_company=True,
                              string="NVT/Cách ly")
    rejected_id = fields.Many2one("stock.location", required=True, ondelete="restrict", check_company=True,
                                  string="Hàng không đạt")
    verification_id = fields.Many2one("stock.location", required=True, ondelete="restrict", check_company=True,
                                      string="Hàng chờ xác minh")

    _unique_company = models.Constraint("UNIQUE(company_id)", "Công ty chỉ có một cấu hình cách ly.")

    @api.constrains("company_id", "root_id", "rejected_id", "verification_id")
    def _gs25_check_location_tree(self):
        for config in self:
            (config.root_id | config.rejected_id | config.verification_id).check_access("read")
            warehouse = config.company_id._gs25_get_store_warehouse().sudo()
            config.sudo()._gs25_check_layout(warehouse)

    def _gs25_check_layout(self, warehouse):
        self.ensure_one()
        root, rejected, verify = self.root_id, self.rejected_id, self.verification_id
        blocked = {warehouse.lot_stock_id.id, warehouse.wh_input_stock_loc_id.id}
        root_path = {int(node) for node in (root.parent_path or "").split("/") if node}
        warehouse_path = {int(node) for node in (warehouse.view_location_id.parent_path or "").split("/") if node}
        if not warehouse.gs25_store_scope or not warehouse.view_location_id or (
            warehouse.view_location_id.id not in root_path or root.id in warehouse_path or blocked & root_path
            or root.usage not in ("view", "internal")
            or rejected == verify or rejected.location_id != root or verify.location_id != root
            or any(not loc.active or loc.company_id != self.company_id for loc in (root, rejected, verify))
            or rejected.usage != "internal" or verify.usage != "internal"
        ):
            raise ValidationError("Vị trí cách ly phải thuộc NVT, ngoài cây tồn bán và Đầu vào, có hai vị trí con nội bộ riêng.")
