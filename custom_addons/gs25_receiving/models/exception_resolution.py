from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, ValidationError

from .receipt_stock import _lock_stock_records
from .receiving_exception import ROLE
from .receiving_line import _check_quantity


WORKFLOW = {
    "accept_dw": ("warehouse", ("sent_dw",), "verifying", False),
    "request_info": ("warehouse", ("verifying",), "awaiting_info", "user"),
    "supply_info": ("user", ("awaiting_info",), "verifying", "warehouse"),
    "respond": ("warehouse", ("verifying",), "answered", "manager"),
    "agree": ("manager", ("answered",), "handling", "warehouse"),
    "review": ("manager", ("answered", "handling"), "verifying", "warehouse"),
    "close": ("manager", ("handling",), "closed", "warehouse"),
}
EVENT_LABELS = {
    "forward": "Chuyển kho tổng", "accept_dw": "DW tiếp nhận", "request_info": "DW yêu cầu bổ sung",
    "supply_info": "NVT bổ sung thông tin", "respond": "DW phản hồi", "agree": "Thống nhất phương án",
    "review": "Yêu cầu xem xét lại", "close": "Đóng hồ sơ", "plan": "DW đề xuất phương án",
    "withdraw": "DW rút phương án", "reinspect": "Kiểm tra lại hàng cách ly",
    "start": "Bắt đầu thực hiện", "progress": "Ghi nhận tiến độ thực tế",
    "finish": "Xác nhận chứng từ kho", "refresh": "Đối chiếu chuyến thay thế",
    "recount_verified": "Mở lần đếm lại theo đối soát",
}
CASE_PLAN_STATES = ("answered", "handling", "closed")
VERIFIED_SHORTAGE_CAUSES = ("document_overstated", "transport_loss", "count_error")


class ReceivingException(models.Model):
    _inherit = "gs25.receiving.exception"

    state = fields.Selection(selection_add=[
        ("verifying", "DW đang xác minh"), ("awaiting_info", "NVT cần bổ sung"),
        ("answered", "Đã phản hồi, chờ NVT thống nhất"), ("handling", "Đang xử lý phương án"),
        ("closed", "Đã hoàn tất"),
    ], ondelete={state: "set default" for state in ("verifying", "awaiting_info", "answered", "handling", "closed")})
    response_version = fields.Integer(default=1, readonly=True, string="Phiên bản phản hồi")
    resolution_version = fields.Integer(readonly=True, string="Phiên bản thao tác")
    resolution_event_ids = fields.One2many(
        "gs25.receiving.exception.event", "case_id", readonly=True, string="Lịch sử xác minh và thực hiện",
    )
    dw_received_at = fields.Datetime(readonly=True, string="DW tiếp nhận lúc")
    dw_responded_at = fields.Datetime(readonly=True, string="DW phản hồi lúc")
    agreed_at = fields.Datetime(readonly=True, string="Thống nhất lúc")
    execution_started_at = fields.Datetime(readonly=True, string="Bắt đầu thực hiện lúc")
    closed_at = fields.Datetime(readonly=True, string="Hoàn tất lúc")
    closed_by = fields.Many2one("res.users", readonly=True, string="Người đóng hồ sơ")
    response_due_at = fields.Datetime(readonly=True, string="Hạn phản hồi")
    resolution_due_at = fields.Datetime(readonly=True, string="Hạn xử lý")
    overdue = fields.Boolean(compute="_compute_rc4_overdue", string="Quá hạn")
    ready_to_close = fields.Boolean(compute="_compute_rc4_ready", string="Đủ điều kiện đóng")
    can_open_resolution_plans = fields.Boolean(compute="_compute_resolution_plan_navigation")
    can_act_on_resolution_plans = fields.Boolean(compute="_compute_resolution_plan_navigation")

    @api.depends("state", "line_ids.plan_ids.can_act_on_plan", "line_ids.plan_ids.can_start_stock", "line_ids.plan_ids.can_finish_stock",
                 "line_ids.plan_ids.can_reinspect_rc4", "line_ids.plan_ids.can_refresh_rc4", "line_ids.plan_ids.can_verified_recount")
    @api.depends_context("uid")
    def _compute_resolution_plan_navigation(self):
        for case in self:
            case.can_open_resolution_plans = case.state in CASE_PLAN_STATES
            case.can_act_on_resolution_plans = case.state == "handling" and any(
                plan.can_act_on_plan and (plan.can_start_stock or plan.can_finish_stock
                                         or plan.can_reinspect_rc4 or plan.can_refresh_rc4 or plan.can_verified_recount)
                for plan in case.line_ids.plan_ids
            )

    def action_resolution_plans(self):
        self.ensure_one()
        self.check_access("read")
        self._gs25_require_state(CASE_PLAN_STATES, current=False)
        Plan = self.env["gs25.receiving.exception.plan"]
        Plan.check_access("read")
        return {"type": "ir.actions.act_window", "name": "Phương án xử lý", "res_model": Plan._name,
                "view_mode": "list,form", "domain": [("line_id.exception_id", "=", self.id)],
                "views": [(self.env.ref("gs25_receiving.view_exception_plan_list_readonly").id, "list"),
                          (self.env.ref("gs25_receiving.view_exception_plan_readonly").id, "form")]}

    @api.depends("state", "response_due_at", "resolution_due_at", "dw_responded_at")
    def _compute_rc4_overdue(self):
        now = fields.Datetime.now()
        for case in self:
            case.overdue = case.state not in ("closed", "cancelled") and bool(
                (not case.dw_responded_at and case.response_due_at and case.response_due_at < now)
                or (case.resolution_due_at and case.resolution_due_at < now)
            )

    @api.depends("state", "verified_recount_revision", "picking_id.gs25_receiving_state",
                 "line_ids.plan_ids.state", "line_ids.plan_ids.executed_qty")
    def _compute_rc4_ready(self):
        for case in self:
            case.ready_to_close = case.state == "handling" and case._gs25_rc4_complete()

    def _gs25_rc4_policy(self):
        return self.env["gs25.receiving.resolution.policy"].sudo().search([("company_id", "=", self.company_id.id)])

    def _gs25_rc4_scope(self):
        self.ensure_one()
        picking = self.picking_id.sudo()
        if (
            not self.forwarded_at or self.company_id not in self.env.companies
            or picking.state == "cancel" or self.central_warehouse_id != self.company_id.sudo()._gs25_get_central_warehouse()
            or self.store_warehouse_id != self.company_id.sudo()._gs25_get_store_warehouse()
            or not picking._gs25_receiving_sources()
        ):
            raise AccessError("Hồ sơ chưa chuyển hoặc không thuộc tuyến DW – NVT được phép.")

    def _gs25_rc4_lock(self, role, version=None):
        self.ensure_one()
        if (role != "warehouse" and self.env.user._gs25_inventory_role() == "dw"
                or not self.env.user.has_group(ROLE + role)):
            raise AccessError("Bạn không có vai trò được phép xử lý bước này.")
        self.check_access("read")
        self._gs25_rc4_scope()
        _lock_stock_records(self.picking_id.sudo())
        self.invalidate_recordset()
        self.check_access("read")
        self._gs25_rc4_scope()
        if version is not None and version != self.resolution_version:
            raise ValidationError("Hồ sơ đã thay đổi. Hãy mở lại thao tác.")
        if not self._gs25_source_current():
            raise ValidationError("Kết quả nguồn đã lỗi thời. Cần đối chiếu trước khi xử lý.")

    def _gs25_rc4_event(self, operation, note, *, plan=None, attachments=None, extra=None, changes=None):
        self.ensure_one()
        vals = dict(changes or {}, resolution_version=self.resolution_version + 1)
        self._gs25_update(vals)
        event = self.env["gs25.receiving.exception.event"].sudo().with_context({}).create(dict(extra or {}, **{
            "case_id": self.id, "operation": operation, "note": note, "actor_id": self.env.uid,
            "response_version": self.response_version, "operation_version": self.resolution_version,
            "plan_id": plan.id if plan else False,
        }))
        if attachments:
            attachments.sudo().write({"res_model": event._name, "res_id": event.id})
            event.write({"evidence_ids": [Command.set(attachments.ids)]})
        self._gs25_touch_receipt()
        self._gs25_log(Markup("%s — %s") % (EVENT_LABELS[operation], note))
        return event

    def action_forward(self):
        result = super().action_forward()
        policy = self._gs25_rc4_policy()
        response_due = fields.Datetime.add(self.forwarded_at, minutes=policy.response_minutes) if policy.response_minutes else False
        processing_due = fields.Datetime.add(self.forwarded_at, minutes=policy.resolution_minutes) if policy.resolution_minutes else False
        self._gs25_rc4_event("forward", "Chuyển hồ sơ theo tuyến cung ứng.", changes={
            "response_due_at": response_due, "resolution_due_at": processing_due,
        })
        return result

    def _gs25_rc4_proposals(self):
        return self._gs25_current_lines().plan_ids.filtered(
            lambda plan: plan.origin == "dw" and plan.response_version == self.response_version and plan.state == "proposed"
        )

    def _gs25_rc4_complete(self):
        lines = self._gs25_current_lines()
        if (not self._gs25_source_current() or self.verified_recount_pending
                or self.picking_id.sudo().gs25_receiving_state != "completed"):
            return False
        if not lines:
            return bool(self.verified_recount_revision and self.verified_recount_revision == self.count_revision)
        for line in lines:
            if line.plan_ids.filtered(lambda p: p.origin == "dw" and p.state in ("proposed", "agreed", "executing")):
                return False
            if line.plan_ids.sudo().filtered(lambda p:
                (p.execution_picking_id and p.execution_picking_id.state not in ("done", "cancel"))
                or (p.replacement_receipt_id and (
                    p.replacement_receipt_id.state != "cancel"
                    and p.replacement_receipt_id.gs25_receiving_state != "completed"
                ))
                or (p.execution_scrap_id and p.execution_scrap_id.state != "done")
            ):
                return False
            if line.uom_id.compare(line.executed_qty + line._gs25_rc4_overlap_done(), line.quantity) != 0:
                return False
        return True

    def _gs25_rc4_transition(self, operation, version, note, attachments=None):
        self.ensure_one()
        if operation not in WORKFLOW:
            raise ValidationError("Thao tác phản hồi không hợp lệ.")
        role, before, after, recipients = WORKFLOW[operation]
        self._gs25_rc4_lock(role, version)
        self._gs25_require_state(before)
        note = (note or "").strip()
        if not note:
            raise ValidationError("Cần nhập nội dung hoặc lý do.")
        now = fields.Datetime.now()
        changes = {"state": after}
        plans = self._gs25_rc4_proposals()
        if operation == "accept_dw":
            changes["dw_received_at"] = now
        if operation == "respond":
            if not plans:
                raise ValidationError("Cần ghi phương án theo dòng trước khi gửi phản hồi.")
            plans._gs25_rc4_check_capacity()
            claims = plans.filtered(lambda plan: plan.verification in VERIFIED_SHORTAGE_CAUSES)
            if claims and not attachments:
                evidenced = self.sudo().resolution_event_ids.filtered(
                    lambda event: event.operation == "plan" and event.evidence_ids
                ).plan_id
                if any(plan.id not in evidenced.ids for plan in claims):
                    raise ValidationError("Đính kèm biên bản xác minh nguyên nhân sai lệch trước khi gửi phản hồi.")
            changes["dw_responded_at"] = now
        if operation == "agree":
            if not plans:
                raise ValidationError("Phiên bản hiện hành chưa có phương án để thống nhất.")
            if self.resolution_event_ids.filtered(
                lambda event: event.response_version == self.response_version
                and event.operation == "respond" and event.actor_id.id == self.env.uid
            ):
                raise AccessError("Người gửi phản hồi DW không tự thống nhất phản hồi thay NVT.")
            plans._gs25_rc4_check_capacity()
            for plan in plans:
                plan._gs25_rc4_check_approval()
            plans._gs25_rc4_write({"state": "agreed", "agreed_by": self.env.uid, "agreed_at": now})
            changes["agreed_at"] = now
        if operation == "review":
            if self.verified_recount_revision == self.count_revision and not self._gs25_current_lines():
                raise ValidationError("Kết quả đếm lại đã khớp. Hoàn tất tiếp nhận trước khi đóng hồ sơ.")
            active = self._gs25_current_lines().plan_ids.filtered(lambda p: p.origin == "dw")
            active.filtered(lambda p: p.state == "executing")._gs25_cancel_unposted_resolution()
            active.filtered(lambda p: p.state in ("proposed", "agreed"))._gs25_rc4_write({"state": "superseded"})
            changes.update(response_version=self.response_version + 1, agreed_at=False)
        if operation == "close":
            if not self._gs25_rc4_complete():
                raise ValidationError("Còn nghĩa vụ, phần giao nhau hoặc chứng từ chưa hoàn tất.")
            changes.update(closed_by=self.env.uid, closed_at=now)
        result = self._gs25_rc4_event(operation, note, attachments=attachments, changes=changes)
        if recipients:
            self._gs25_notify(recipients, "GS25 - " + EVENT_LABELS[operation], detail=note)
        return result

    def _gs25_rc4_open(self, operation, line=None, plan=None):
        self.ensure_one()
        self.check_access("read")
        self._gs25_rc4_scope()
        if operation in WORKFLOW:
            role, before, _, _ = WORKFLOW[operation]
            if not self.env.user.has_group(ROLE + role):
                raise AccessError("Bạn không có vai trò được phép xử lý bước này.")
            self._gs25_require_state(before)
        context = {
            "default_case_id": self.id, "default_operation": operation,
            "default_version": self.resolution_version, "default_line_id": line.id if line else False,
            "default_plan_id": plan.id if plan else False,
        }
        if operation == "respond":
            context.update(dialog_size="extra-large", default_response_line_ids=[
                Command.create({"line_id": line.id}) for line in self._gs25_current_lines()
            ])
        return {
            "type": "ir.actions.act_window", "name": EVENT_LABELS[operation],
            "res_model": "gs25.receiving.resolution.wizard", "view_mode": "form", "target": "new",
            "context": context,
        }

    def action_rc4_accept(self):
        return self._gs25_rc4_open("accept_dw")

    def action_rc4_request(self):
        return self._gs25_rc4_open("request_info")

    def action_rc4_supply(self):
        return self._gs25_rc4_open("supply_info")

    def action_rc4_respond(self):
        return self._gs25_rc4_open("respond")

    def action_rc4_agree(self):
        return self._gs25_rc4_open("agree")

    def action_rc4_review(self):
        return self._gs25_rc4_open("review")

    def action_rc4_close(self):
        return self._gs25_rc4_open("close")


class ReceivingExceptionEvent(models.Model):
    _name = "gs25.receiving.exception.event"
    _description = "Lịch sử phản hồi ngoại lệ Receiving"
    _order = "operation_version desc, id desc"

    case_id = fields.Many2one("gs25.receiving.exception", required=True, index=True, ondelete="restrict", string="Hồ sơ")
    plan_id = fields.Many2one("gs25.receiving.exception.plan", ondelete="restrict", string="Phương án")
    operation = fields.Selection(list(EVENT_LABELS.items()), required=True, string="Sự kiện")
    actor_id = fields.Many2one("res.users", readonly=True, required=True, string="Người thực hiện")
    note = fields.Text(required=True, string="Nội dung")
    response_version = fields.Integer(readonly=True, string="Phiên bản phản hồi")
    operation_version = fields.Integer(readonly=True, string="Phiên bản thao tác")
    evidence_ids = fields.Many2many("ir.attachment", string="Bằng chứng")
    inspected_qty = fields.Float(digits="Product Unit", string="Lượng kiểm tra lại")
    lot_id = fields.Many2one("stock.lot", readonly=True, ondelete="restrict", string="Lô đã kiểm tra")
    expiration_snapshot = fields.Datetime(readonly=True, string="HSD tại lần kiểm tra lại")
    original_quality_id = fields.Many2one("gs25.receiving.quality.line", readonly=True, ondelete="restrict",
                                          string="Kết quả QC gốc")
    inspection_result = fields.Selection([("pass", "Đạt"), ("fail", "Không đạt")], string="Kết quả mới")
    ownership_verified = fields.Boolean(string="Đã xác minh nguồn và quyền sở hữu")
    _unique_event_version = models.Constraint("UNIQUE(case_id, operation_version)", "Phiên bản sự kiện hồ sơ đã tồn tại.")

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            raise AccessError("Chỉ tạo sự kiện qua thao tác xử lý ngoại lệ.")
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su or set(vals) != {"evidence_ids"}:
            raise AccessError("Lịch sử xử lý ngoại lệ đã được khóa.")
        return super().write(vals)

    def unlink(self):
        raise AccessError("Giữ lịch sử xử lý ngoại lệ để đối soát.")


class ReceivingResolutionPolicy(models.Model):
    _name = "gs25.receiving.resolution.policy"
    _description = "Cấu hình thẩm quyền và thời hạn xử lý ngoại lệ"
    _rec_name = "company_id"
    _check_company_auto = True

    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company, string="Công ty")
    response_minutes = fields.Integer(string="Hạn phản hồi (phút, 0 = chưa cấu hình)")
    resolution_minutes = fields.Integer(string="Hạn xử lý (phút, 0 = chưa cấu hình)")
    dw_return_location_id = fields.Many2one("stock.location", ondelete="restrict", check_company=True,
                                             string="Vị trí giữ hàng trả tại DW")
    allow_replacement = fields.Boolean(string="Cho phép giao thay thế có xác minh")
    allow_makeup = fields.Boolean(string="Cho phép lập chuyến bổ sung thủ công theo biên bản")
    scrap_approver_ids = fields.Many2many("res.users", "gs25_rc4_scrap_approve_rel", string="Được duyệt tiêu hủy")
    scrap_executor_ids = fields.Many2many("res.users", "gs25_rc4_scrap_execute_rel", string="Được thực hiện tiêu hủy")
    release_approver_ids = fields.Many2many("res.users", "gs25_rc4_release_approve_rel", string="Được duyệt giải phóng")
    release_executor_ids = fields.Many2many("res.users", "gs25_rc4_release_execute_rel", string="Được thực hiện giải phóng")
    _unique_company = models.Constraint("UNIQUE(company_id)", "Mỗi công ty chỉ có một chính sách ngoại lệ.")
    _positive_deadlines = models.Constraint(
        "CHECK(response_minutes >= 0 AND resolution_minutes >= 0)", "Thời hạn SLA không được âm.",
    )


class ReceivingExceptionLine(models.Model):
    _inherit = "gs25.receiving.exception.line"

    can_respond_rc4 = fields.Boolean(compute="_compute_rc4_can_respond")
    agreed_qty = fields.Float(compute="_compute_rc4_progress_quantities", digits="Product Unit",
                              string="Lượng đã thống nhất")
    in_progress_qty = fields.Float(compute="_compute_rc4_progress_quantities", digits="Product Unit",
                                   string="Lượng đang thực hiện")
    original_shortage_open = fields.Boolean(compute="_compute_rc4_progress_quantities",
                                            string="Thiếu gốc còn chờ đối soát")
    replenished_qty = fields.Float(compute="_compute_rc4_progress_quantities", digits="Product Unit",
                                  string="Lượng giao bù đã nhập tồn bán")

    @api.depends("kind", "plan_ids.origin", "plan_ids.state", "plan_ids.method",
                 "plan_ids.agreed_at", "plan_ids.executed_qty", "plan_ids.quantity")
    def _compute_rc4_progress_quantities(self):
        for line in self:
            plans = line.plan_ids.filtered(lambda plan: plan.origin == "dw")
            makeup = plans.filtered(lambda plan: plan.method == "makeup") if line.kind == "shortage" else plans.browse()
            plans -= makeup
            line.replenished_qty = line.uom_id.round(sum(makeup.mapped("executed_qty")))
            line.agreed_qty = line.uom_id.round(sum(
                plan.quantity if plan.state in ("agreed", "executing", "executed") else plan.executed_qty
                for plan in plans
            ))
            line.in_progress_qty = line.uom_id.round(sum(
                plan.quantity - plan.executed_qty for plan in plans if plan.state == "executing"
            ))
            line.original_shortage_open = line.kind == "shortage" and line.uom_id.compare(line.remaining_qty, 0) > 0

    @api.depends("revision", "exception_id.revision", "exception_id.state", "exception_id.stale")
    @api.depends_context("uid")
    def _compute_rc4_can_respond(self):
        can_respond = self.env.user.has_group(ROLE + "warehouse")
        for line in self:
            case = line.exception_id
            line.can_respond_rc4 = (
                can_respond and case.state == "verifying" and line.revision == case.revision and not case.stale
            )

    def _gs25_rc4_overlap_line(self):
        self.ensure_one()
        if self.kind not in ("extra", "excess", "wrong"):
            return self.browse()
        related = self.exception_id.sudo().picking_id.gs25_exception_ids.filtered(
            lambda c: c.kind == "kd" and c._gs25_source_current() and c.state != "cancelled"
        )
        return related._gs25_current_lines().filtered(lambda line: line.count_line_id == self.count_line_id) \
            if related else self.browse()

    def _gs25_rc4_overlap_done(self):
        self.ensure_one()
        counterpart = self._gs25_rc4_overlap_line()
        if not counterpart or counterpart.overlap_status != "verified":
            return 0.0
        return max(0.0, min(counterpart.overlap_qty,
                            counterpart.executed_qty - (counterpart.quantity - counterpart.overlap_qty)))

    def _gs25_rc4_capacity(self):
        self.ensure_one()
        linked = self._gs25_rc4_overlap_line()
        if linked:
            if linked.overlap_status != "verified":
                raise ValidationError("Cần xác minh phần giao nhau SL–KĐ trước khi phân bổ.")
            return self.uom_id.round(self.quantity - linked.overlap_qty)
        return self.quantity

    def action_rc4_plan(self):
        self.ensure_one()
        self.check_access("read")
        case = self.exception_id
        if not self.env.user.has_group(ROLE + "warehouse"):
            raise AccessError("Chỉ kho tổng được đề xuất phương án phản hồi.")
        case._gs25_require_state(("verifying",))
        return case._gs25_rc4_open("plan", line=self)


class ReceivingExceptionPlan(models.Model):
    _inherit = "gs25.receiving.exception.plan"

    origin = fields.Selection([("store", "Cửa hàng đề xuất"), ("dw", "Kho tổng phản hồi")], default="store",
                              required=True, readonly=True, string="Nguồn phương án")
    response_version = fields.Integer(readonly=True, string="Phiên bản phản hồi")
    state = fields.Selection(selection_add=[("superseded", "Đã thay thế / cần xem lại")],
                             ondelete={"superseded": "set default"})
    agreed_by = fields.Many2one("res.users", readonly=True, string="Người thống nhất")
    agreed_at = fields.Datetime(readonly=True, string="Thống nhất lúc")
    started_at = fields.Datetime(readonly=True, string="Bắt đầu lúc")
    executed_at = fields.Datetime(readonly=True, string="Thực hiện lúc")
    verification = fields.Selection([
        ("unknown", "Chưa xác định"), ("unshipped", "Chưa xuất từ DW"),
        ("in_transit", "DW đã xuất, NVT chưa nhận"), ("posted", "Có tồn cách ly xác định"),
        ("document_overstated", "DW giao thiếu, chứng từ xuất ghi thừa"),
        ("transport_loss", "Đã xác minh thất thoát khi vận chuyển"),
        ("count_error", "Đã xác minh sai sót kiểm đếm"),
        ("custody", "Giữ vật lý, chưa đủ căn cứ ghi tồn"),
    ], readonly=True, string="Căn cứ xác minh")
    replacement_receipt_id = fields.Many2one("stock.picking", readonly=True, ondelete="restrict",
                                             string="Phiếu nhận giao bổ sung / thay thế")
    execution_scrap_id = fields.Many2one("stock.scrap", readonly=True, ondelete="restrict", string="Chứng từ tiêu hủy")
    can_withdraw_rc4 = fields.Boolean(compute="_compute_rc4_withdraw")

    def action_open_resolution_detail(self):
        self.ensure_one()
        self.check_access("read")
        case = self.line_id.exception_id
        case.check_access("read")
        case._gs25_require_state(CASE_PLAN_STATES, current=False)
        return {
            "type": "ir.actions.act_window", "name": "Phương án xử lý",
            "res_model": self._name, "res_id": self.id,
            "views": [(self.env.ref("gs25_receiving.view_exception_plan_readonly").id, "form")],
        }

    @api.depends("origin", "state", "response_version", "line_id.exception_id.state",
                 "line_id.exception_id.response_version")
    @api.depends_context("uid")
    def _compute_rc4_withdraw(self):
        warehouse = self.env.user.has_group(ROLE + "warehouse")
        for plan in self:
            case = plan.line_id.exception_id
            plan.can_withdraw_rc4 = (
                warehouse and plan.origin == "dw" and plan.state == "proposed"
                and case.state == "verifying" and plan.response_version == case.response_version
            )

    def _gs25_rc4_write(self, vals):
        return super(ReceivingExceptionPlan, self.sudo())._gs25_write_resolution(vals)

    @api.model
    def _gs25_rc4_add(self, line, method, quantity, note, verification, version, attachments=None):
        line.ensure_one()
        line.check_access("read")
        case = line.exception_id
        case._gs25_rc4_lock("warehouse", version)
        case._gs25_require_state(("verifying",))
        if line.revision != case.revision:
            raise ValidationError("Chỉ xử lý dòng ngoại lệ hiện hành.")
        note = (note or "").strip()
        if not note:
            raise ValidationError("Cần ghi kết quả xác minh và căn cứ của phương án.")
        _check_quantity(quantity, line.uom_id)
        if not quantity or (line.kind == "shortage" and method not in ("reconcile", "makeup", "hold")):
            raise ValidationError("Phương án không phù hợp số lượng hoặc loại ngoại lệ.")
        if method == "makeup" and line.kind != "shortage":
            raise ValidationError("Giao bổ sung chỉ áp dụng cho nghĩa vụ thiếu.")
        if verification == "posted" and not line.posted_isolation_qty:
            raise ValidationError("Dòng này chưa có tồn cách ly theo chứng từ.")
        if verification == "in_transit" and (line.kind != "shortage" or not line.source_move_line_id):
            raise ValidationError("Không có dòng DW thực xuất làm căn cứ thiếu khi nhận.")
        if verification == "unshipped" and line.kind == "shortage" and line.source_move_line_id:
            raise ValidationError("Dòng SL này phát sinh từ lượng đã xuất. Lượng DX chưa xuất là nghĩa vụ khác.")
        if verification in VERIFIED_SHORTAGE_CAUSES and (
            line.kind != "shortage" or method != "reconcile" or not line.source_move_line_id
        ):
            raise ValidationError("Nguyên nhân này chỉ áp dụng khi đối soát thiếu từ dòng DW đã xuất.")
        record = super(ReceivingExceptionPlan, self.sudo())._gs25_create_resolution({
            "line_id": line.id, "method": method, "quantity": quantity, "note": note,
            "origin": "dw", "verification": verification, "response_version": case.response_version,
        })
        record._gs25_rc4_check_capacity()
        case._gs25_rc4_event("plan", note, plan=record, attachments=attachments)
        return record

    def _gs25_rc4_check_capacity(self):
        for line in self.line_id:
            plans = line.plan_ids.filtered(lambda p: p.origin == "dw")
            applied = {"source": 0.0, "makeup": 0.0}
            for plan in plans:
                lane = "makeup" if line.kind == "shortage" and plan.method == "makeup" else "source"
                applied[lane] += plan.quantity if plan.state in ("proposed", "agreed", "executing") else plan.executed_qty
            if (line.uom_id.compare(applied["source"], line._gs25_rc4_capacity()) > 0
                    or line.uom_id.compare(applied["makeup"], line.quantity) > 0):
                raise ValidationError("Phương án vượt lượng còn được phân bổ sau đối chiếu SL–KĐ.")

    def _gs25_rc4_check_approval(self):
        self.ensure_one()
        if self.method in ("scrap", "release"):
            policy = self.line_id.exception_id._gs25_rc4_policy()
            if self.env.uid not in policy[self.method + "_approver_ids"].ids:
                raise AccessError("Chưa có cấu hình thẩm quyền duyệt phương án này cho tài khoản.")

    def _gs25_rc4_withdraw(self, version, note):
        self.ensure_one()
        self.check_access("read")
        case = self.line_id.exception_id
        case._gs25_rc4_lock("warehouse", version)
        case._gs25_require_state(("verifying",))
        if self.origin != "dw" or self.state != "proposed" or self.response_version != case.response_version or not note:
            raise ValidationError("Chỉ rút phản hồi dự thảo hiện hành và phải ghi lý do.")
        self._gs25_rc4_write({"state": "superseded"})
        case._gs25_rc4_event("withdraw", note, plan=self)

    def action_rc4_withdraw(self):
        return self.line_id.exception_id._gs25_rc4_open("withdraw", plan=self)
