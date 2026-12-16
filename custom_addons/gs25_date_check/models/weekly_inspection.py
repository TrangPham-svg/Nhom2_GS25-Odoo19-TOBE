from collections import defaultdict
from math import isfinite, isclose

from markupsafe import Markup
from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError


USER = "gs25_date_check.group_gs25_date_check_user"
MANAGER = "gs25_date_check.group_gs25_date_check_manager"
ACTIONS = [
    ("priority_sale", "Ưu tiên bán"), ("monitor", "Tiếp tục theo dõi"), ("remove", "Loại bỏ"),
]


def check_quantity(quantity, unit):
    if (not isfinite(quantity) or quantity < 0 or not isclose(
            quantity, unit.round(quantity), rel_tol=0, abs_tol=unit.rounding * 1e-7)):
        raise ValidationError("Số lượng phải không âm và phù hợp đơn vị tính của sản phẩm.")


class DateCheckInspection(models.Model):
    _inherit = "gs25.date.check.record"

    inspection_required = fields.Boolean(readonly=True, copy=False)
    inspection_revision = fields.Integer(readonly=True, copy=False, string="Phiên bản kiểm đếm")
    inspection_line_ids = fields.One2many("gs25.date.check.inspection.line", "record_id",
                                         readonly=True, copy=False, string="Lịch sử kiểm đếm")
    current_inspection_line_ids = fields.One2many("gs25.date.check.inspection.line", "record_id",
                                                  compute="_compute_inspection", string="Kiểm đếm hiện hành")
    snapshot_total = fields.Float(compute="_compute_inspection", string="Tổng tồn snapshot")
    counted_total = fields.Float(compute="_compute_inspection", string="Tổng thực đếm")
    inspection_uom_name = fields.Char(related="product_id.uom_id.name", string="Đơn vị kiểm đếm")
    inspection_status = fields.Selection([
        ("new", "Chưa chụp tồn"), ("pending", "Chưa đếm đủ"), ("matched", "Khớp tồn theo vị trí"),
        ("difference", "Có sai lệch cần xác minh"),
    ], compute="_compute_inspection", string="Kết quả đối chiếu")
    expiry_remaining_days = fields.Integer(compute="_compute_expiry_days", string="Số ngày HSD còn lại")
    expiry_status = fields.Selection(related="lot_id.gs25_expiry_status", string="Trạng thái HSD")
    barcode = fields.Char(related="product_id.barcode", string="Barcode")
    recount_reason = fields.Text(string="Lý do yêu cầu kiểm tra lại", copy=False)
    decision_action = fields.Selection(ACTIONS, readonly=True, copy=False, string="Phương án cuối cùng")
    decision_quantity = fields.Float(readonly=True, copy=False, string="Số lượng duyệt")
    decision_review_at = fields.Datetime(readonly=True, copy=False, string="Lịch kiểm tra lại đã duyệt")
    decision_reason = fields.Text(readonly=True, copy=False, string="Căn cứ quyết định")
    decided_by_id = fields.Many2one("res.users", readonly=True, copy=False, string="Người duyệt")
    decided_at = fields.Datetime(readonly=True, copy=False, string="Duyệt lúc")
    handling_action = fields.Selection(ACTIONS, compute="_compute_handling_action", store=True,
                                       string="Phương án xử lý")
    schedule_id = fields.Many2one("gs25.date.check.schedule", check_company=True, copy=False,
                                  ondelete="restrict", string="Lịch kiểm tra liên quan")

    @api.depends("decision_action", "proposed_action")
    def _compute_handling_action(self):
        for record in self:
            record.handling_action = record.decision_action or record.proposed_action

    @api.depends("expiration_date")
    def _compute_expiry_days(self):
        now = fields.Datetime.now()
        for record in self:
            record.expiry_remaining_days = (
                (fields.Date.context_today(record, record.expiration_date) - fields.Date.context_today(record, now)).days
                if record.expiration_date else 0
            )

    @api.depends("inspection_revision", "inspection_line_ids.counted", "inspection_line_ids.counted_qty",
                 "inspection_line_ids.system_qty", "inspection_line_ids.revision")
    def _compute_inspection(self):
        for record in self:
            lines = record.inspection_line_ids.filtered(lambda line: line.revision == record.inspection_revision)
            record.current_inspection_line_ids = lines
            record.snapshot_total = sum(lines.mapped("system_qty"))
            record.counted_total = sum(lines.filtered("counted").mapped("counted_qty"))
            if not lines:
                record.inspection_status = "new"
            elif not all(lines.mapped("counted")):
                record.inspection_status = "pending"
            else:
                record.inspection_status = "difference" if any(lines.mapped("is_difference")) else "matched"

    def _gs25_protected_fields(self):
        return super()._gs25_protected_fields() | {
            "inspection_required", "inspection_revision", "inspection_line_ids", "current_inspection_line_ids",
            "decision_action", "decision_quantity", "decision_review_at", "decision_reason",
            "decided_by_id", "decided_at", "handling_action",
        }

    @api.model_create_multi
    def create(self, vals_list):
        # Existing rows keep the legacy entry point. Every newly saved inspection uses a snapshot.
        if self._gs25_is_warehouse_actor(self.env.user):
            raise AccessError("Date Check chỉ áp dụng cho nghiệp vụ của NVT.")
        records = super().create(vals_list)
        records._gs25_workflow_write({"inspection_required": True})
        records._gs25_check_schedule()
        return records

    @api.constrains("schedule_id", "lot_id")
    def _gs25_check_schedule(self):
        for record in self.filtered("schedule_id"):
            schedule = record.schedule_id
            schedule.check_access("read")
            if schedule.assignee_id != self.env.user and not self.env.user.has_group(MANAGER):
                raise AccessError("Chỉ người được phân công được ghi kết quả của lịch này.")
            if not schedule._gs25_matches_product(record.product_id):
                raise ValidationError("Sản phẩm không thuộc phạm vi của lịch kiểm tra.")

    def write(self, vals):
        if "lot_id" in vals and any(
            record.inspection_revision and record.lot_id.id != vals["lot_id"] for record in self
        ):
            raise ValidationError("Phiếu đã chụp tồn cho lô này. Hãy lập phiếu mới để kiểm tra lô khác.")
        if "recount_reason" in vals and not self.env.user.has_group(MANAGER):
            raise AccessError("Chỉ quản lý được nhập lý do yêu cầu kiểm tra lại.")
        if vals and set(vals) <= {"return_reason", "recount_reason"} and "recount_reason" in vals:
            self._gs25_lock_for_manager()
            if any(record.state not in ("waiting", "approved") or not record.inspection_revision for record in self):
                raise ValidationError("Chỉ ghi yêu cầu kiểm tra lại cho phiếu đang chờ hoặc đã duyệt.")
            return self._gs25_workflow_write(vals)
        return super().write(vals)

    def _gs25_sales_locations(self):
        self.ensure_one()
        root = self.lot_id.with_company(self.company_id)._get_gs25_nvt_location()
        if not root:
            raise ValidationError("Chưa cấu hình vị trí tồn bán NVT.")
        company = self.company_id.sudo()
        warehouse = getattr(company, "_gs25_get_store_warehouse", lambda: False)()
        if warehouse and hasattr(warehouse, "_gs25_eligible_stock_locations"):
            return warehouse._gs25_eligible_stock_locations()[1]
        return self.env["stock.location"].sudo().search([
            ("id", "child_of", root.id), ("usage", "=", "internal"), ("company_id", "=", company.id),
        ])

    def _gs25_take_snapshot(self, reason=False):
        self.ensure_one()
        self.lot_id.with_company(self.company_id).check_access("read")
        locations = self._gs25_sales_locations()
        quantities = defaultdict(float)
        for quant in self.env["stock.quant"].sudo().search([
            ("company_id", "=", self.company_id.id), ("location_id", "in", locations.ids),
            ("product_id", "=", self.product_id.id), ("lot_id", "=", self.lot_id.id),
        ]):
            quantities[quant.location_id.id] += quant.quantity
        unit = self.product_id.uom_id
        if unit.compare(sum(quantities.values()), 0) <= 0 and not self.inspection_revision:
            raise ValidationError("Lô đã hết tồn bán. Không lập snapshot mới cho lô này.")
        revision = self.inspection_revision + 1
        now = fields.Datetime.now()
        self.env["gs25.date.check.inspection.line"].sudo().create([{
            "record_id": self.id, "revision": revision, "location_id": location.id,
            "system_qty": unit.round(quantities[location.id]), "snapshot_at": now,
            "snapshot_by_id": self.env.uid, "snapshot_expiry": self.expiration_date, "reason": reason,
        } for location in locations.sorted("id")])
        self._gs25_workflow_write({"inspection_required": True, "inspection_revision": revision})

    def action_gs25_take_snapshot(self):
        self.ensure_one()
        self._gs25_lock_records()
        if (not self.env.user.has_group(USER) or self.create_uid != self.env.user
                or self._gs25_is_warehouse_actor(self.env.user)
                or self.state != "draft" or self.inspection_revision):
            raise AccessError("Chỉ người lập phiếu được chụp snapshot đầu tiên ở trạng thái nháp.")
        self._gs25_take_snapshot()

    def action_gs25_inspection_lines(self):
        self.ensure_one()
        self.check_access("read")
        view = self.env.ref("gs25_date_check.view_dc_inspection_line_list")
        return {"type": "ir.actions.act_window", "name": "Kiểm đếm toàn bộ lô",
                "res_model": "gs25.date.check.inspection.line", "view_mode": "list",
                "views": [(view.id, "list")], "target": "current",
                "domain": [("record_id", "=", self.id), ("revision", "=", self.inspection_revision)]}

    def action_gs25_request_recount(self):
        self._gs25_lock_for_manager()
        if (not self.inspection_revision or self.state not in ("waiting", "approved")
                or self.processed_date or self.execution_reported_at or self.reconciled_at
                or self._gs25_has_scrap() or self._gs25_has_quarantine()):
            raise ValidationError("Phiếu đã có xử lý hoặc cách ly. Cần đối soát trước khi yêu cầu kiểm tra lại.")
        reason = (self.recount_reason or "").strip()
        if not reason:
            raise ValidationError("Nhập lý do yêu cầu kiểm tra lại.")
        self._gs25_take_snapshot(reason)
        self._gs25_workflow_write({
            "state": "draft", "returned_by_id": self.env.uid, "returned_date": fields.Datetime.now(),
            "recount_reason": False, "return_reason": reason,
            "decision_action": False, "decision_quantity": 0,
            "decision_review_at": False, "decision_reason": False, "decided_by_id": False, "decided_at": False,
        })
        self._gs25_notify_work("Yêu cầu kiểm tra lại", detail=reason)

    def _gs25_check_count_submission(self):
        self.ensure_one()
        if not self.current_inspection_line_ids or self.inspection_status == "pending":
            raise ValidationError("Chụp tồn và kiểm đếm toàn bộ vị trí của lô, kể cả vị trí đếm được 0.")
        if self.inspection_status == "difference" and not (self.note or "").strip():
            raise ValidationError("Nhập ghi chú cho sai lệch tồn hoặc lệch vị trí.")
        if (self.inspection_status == "matched" and self.quality_result == "good" and not self.proposed_action
                and self.expiry_status == "normal"):
            raise ValidationError("Dùng ghi nhận kết quả bình thường của công việc kiểm tra khi lô không có bất thường.")
        self.current_inspection_line_ids._gs25_stamp_count()

    def action_open_decision(self):
        self._gs25_lock_for_manager()
        if self.state != "waiting" or self.inspection_status in ("new", "pending"):
            raise ValidationError("Chỉ quyết định trên phiếu đã gửi và có kết quả kiểm đếm đầy đủ.")
        return {
            "type": "ir.actions.act_window", "name": "Quyết định phương án xử lý",
            "res_model": "gs25.date.check.decision", "view_mode": "form", "target": "new",
            "context": {"default_record_id": self.id, "default_action": self.proposed_action,
                        "default_quantity": self.checked_quantity, "default_revision": self.inspection_revision},
        }

    def _gs25_decide(self, action, quantity, review_at, reason, revision):
        self._gs25_lock_for_manager()
        if self.state != "waiting" or self.inspection_revision != revision or not self.inspection_required:
            raise ValidationError("Kết quả đã thay đổi. Mở lại phiếu trước khi quyết định.")
        self._check_inspection_result()
        if self.inspection_status in ("new", "pending"):
            raise ValidationError("Chưa có kết quả kiểm đếm đầy đủ.")
        unit = self.product_id.uom_id
        check_quantity(quantity, unit)
        if not quantity or unit.compare(quantity, self.counted_total) > 0:
            raise ValidationError("Lượng duyệt phải dương và không vượt lượng đã kiểm đếm.")
        self._gs25_validate_final_action(action, review_at)
        if action == "priority_sale" and self.inspection_status == "difference":
            raise ValidationError("Cần đối soát sai lệch trước khi ưu tiên bán.")
        if action == "remove":
            self._gs25_lock_lot()
            others = self.sudo().search([
                ("company_id", "=", self.company_id.id), ("lot_id", "=", self.lot_id.id), ("id", "!=", self.id),
                ("state", "=", "approved"), ("handling_action", "=", "remove"),
            ], limit=1)
            if others:
                raise ValidationError("Lô đang có phương án loại bỏ đã duyệt trên phiếu khác.")
        reason = (reason or "").strip()
        if ((self.proposed_action and self.proposed_action != action)
                or self.checked_quantity and unit.compare(quantity, self.checked_quantity)) and not reason:
            raise ValidationError("Nhập lý do khi thay đổi phương án hoặc số lượng đề xuất.")
        self._gs25_workflow_write({
            "state": "approved", "decision_action": action, "decision_quantity": quantity,
            "decision_review_at": review_at if action == "monitor" else False,
            "decision_reason": reason, "decided_by_id": self.env.uid, "decided_at": fields.Datetime.now(),
        })
        self.message_post(body=Markup("<p>Đã duyệt %s · %s %s. %s</p>") % (
            dict(ACTIONS)[action], quantity, unit.name, reason,
        ), subtype_xmlid="mail.mt_note")
        self._gs25_notify_work("Đã duyệt phương án", detail=dict(ACTIONS)[action])

    def _gs25_validate_final_action(self, action, review_at):
        now = fields.Datetime.now()
        expiry = self.expiration_date
        if action not in dict(ACTIONS):
            raise ValidationError("Phương án xử lý không hợp lệ.")
        if action != "remove" and any(
            line.snapshot_expiry != expiry for line in self.current_inspection_line_ids
        ):
            raise ValidationError("HSD đã thay đổi sau khi chụp tồn. Cần xác minh trước khi duyệt phương án bán hoặc theo dõi.")
        if action == "priority_sale" and (self.quality_result != "good" or not expiry or expiry <= now):
            raise ValidationError("Chỉ ưu tiên bán hàng đạt và còn hạn sử dụng.")
        if action == "monitor" and (not expiry or expiry <= now or not review_at or not now < review_at < expiry):
            raise ValidationError("Thời điểm kiểm tra lại phải ở tương lai và trước hạn sử dụng của lô.")

    def _gs25_notify_work(self, title, *, detail=False, managers=False):
        self.ensure_one()
        if managers:
            users = self.env.ref(MANAGER).sudo().all_user_ids
        else:
            users = self.sudo().create_uid
        users = users.filtered(lambda user: (
            user.active and not user.share and user != self.env.user and self.company_id in user.company_ids
            and user.has_group(USER) and not self._gs25_is_warehouse_actor(user)
            and self.with_user(user).with_context(allowed_company_ids=[self.company_id.id]).has_access("read")
        ))
        if users:
            self.sudo().with_context(mail_notify_force_send=False).message_notify(
                partner_ids=users.partner_id.ids, author_id=self.env.ref("base.partner_root").id,
                subject="%s · %s" % (title, self.display_name),
                body=Markup('<p>%s. %s</p><p><a href="/odoo/gs25.date.check.record/%s">Mở phiếu %s</a></p>')
                % (title, detail or "", self.id, self.display_name),
            )

    @api.model
    def _gs25_is_warehouse_actor(self, user):
        return user._gs25_dc_is_dw()

    def _gs25_check_report_actor(self):
        user = self.env.user
        if user._gs25_dc_is_dw() or not (user.has_group(MANAGER) or user.has_group("base.group_system")):
            raise AccessError("Báo cáo hạn sử dụng dành cho quản lý cửa hàng.")


class DateCheckUser(models.Model):
    _inherit = "res.users"

    def _gs25_dc_is_dw(self):
        self.ensure_one()
        return not self.has_group("base.group_system") and any(
            self.env.ref(xmlid, raise_if_not_found=False) and self.has_group(xmlid)
            for xmlid in ("gs25_replenishment.group_gs25_replenishment_central",
                          "gs25_receiving.group_receiving_warehouse")
        )


class DateCheckInspectionLine(models.Model):
    _name = "gs25.date.check.inspection.line"
    _description = "Kiểm đếm lô theo vị trí"
    _order = "revision desc, location_id, id"

    record_id = fields.Many2one("gs25.date.check.record", required=True, ondelete="cascade", readonly=True)
    company_id = fields.Many2one(related="record_id.company_id", store=True)
    location_id = fields.Many2one("stock.location", required=True, readonly=True, ondelete="restrict", string="Vị trí")
    location_name = fields.Char(related="location_id.complete_name", string="Vị trí")
    inspection_uom_name = fields.Char(related="record_id.inspection_uom_name", string="Đơn vị")
    revision = fields.Integer(required=True, readonly=True, string="Lần kiểm đếm")
    system_qty = fields.Float(readonly=True, string="Tồn hệ thống")
    counted_qty = fields.Float(string="Lượng thực đếm")
    counted = fields.Boolean(string="Đã đếm thực tế")
    snapshot_at = fields.Datetime(readonly=True, string="Chụp tồn lúc")
    snapshot_by_id = fields.Many2one("res.users", readonly=True, string="Người chụp tồn")
    snapshot_expiry = fields.Datetime(readonly=True, string="HSD ghi nhận")
    reason = fields.Text(readonly=True, string="Lý do đếm lại")
    counted_at = fields.Datetime(readonly=True, string="Xác nhận số đếm lúc")
    counted_by_id = fields.Many2one("res.users", readonly=True, string="Người kiểm đếm")
    difference_qty = fields.Float(compute="_compute_difference", string="Chênh lệch")
    is_difference = fields.Boolean(compute="_compute_difference")
    editable = fields.Boolean(compute="_compute_editable")

    _unique_position = models.Constraint("UNIQUE(record_id, revision, location_id)", "Vị trí đã có snapshot.")

    @api.depends("system_qty", "counted_qty", "counted", "record_id.product_id.uom_id")
    def _compute_difference(self):
        for line in self:
            unit = line.record_id.product_id.uom_id
            line.difference_qty = unit.round(line.counted_qty - line.system_qty) if line.counted and unit else 0
            line.is_difference = bool(line.difference_qty)

    @api.depends("counted_at", "revision", "record_id.state", "record_id.inspection_revision", "record_id.create_uid")
    @api.depends_context("uid")
    def _compute_editable(self):
        for line in self:
            record = line.record_id
            line.editable = (record.state == "draft" and line.revision == record.inspection_revision
                             and record.create_uid == self.env.user and not line.counted_at)

    def action_gs25_open_count_editor(self):
        self.ensure_one()
        self.check_access("write")
        if not self.editable:
            raise AccessError("Snapshot hoặc số đếm đã khóa. Hãy thực hiện kiểm tra lại.")
        view = self.env.ref("gs25_date_check.view_dc_inspection_line_count_form")
        return {
            "type": "ir.actions.act_window",
            "name": "Nhập thực đếm theo vị trí",
            "res_model": self._name,
            "res_id": self.id,
            "views": [(view.id, "form")],
            "target": "new",
        }

    def write(self, vals):
        if vals.keys() - {"counted", "counted_qty"}:
            raise AccessError("Chỉ được nhập số đếm thực tế.")
        self.record_id._gs25_lock_records()
        self.invalidate_recordset()
        for line in self:
            if not line.editable:
                raise AccessError("Snapshot hoặc số đếm đã khóa. Hãy thực hiện kiểm tra lại.")
            if "counted_qty" in vals:
                check_quantity(vals["counted_qty"], line.record_id.product_id.uom_id)
        return super().write(vals)

    def _gs25_stamp_count(self):
        unstamped = self.filtered(lambda line: not line.counted_at)
        return super(DateCheckInspectionLine, unstamped.sudo()).write({
            "counted_at": fields.Datetime.now(), "counted_by_id": self.env.uid,
        })

    def _gs25_write_snapshot_fields(self, vals):
        return super(DateCheckInspectionLine, self.sudo()).write(vals)


class DateCheckDecision(models.TransientModel):
    _name = "gs25.date.check.decision"
    _description = "Quyết định phương án Date Check"

    record_id = fields.Many2one("gs25.date.check.record", required=True, readonly=True)
    revision = fields.Integer(readonly=True)
    action = fields.Selection(ACTIONS, required=True, string="Phương án cuối cùng")
    quantity = fields.Float(required=True, string="Số lượng duyệt")
    review_at = fields.Datetime(string="Ngày kiểm tra lại")
    reason = fields.Text(string="Căn cứ quyết định")

    def action_confirm(self):
        self.ensure_one()
        self.record_id._gs25_decide(self.action, self.quantity, self.review_at, self.reason, self.revision)
        return {"type": "ir.actions.act_window_close"}
