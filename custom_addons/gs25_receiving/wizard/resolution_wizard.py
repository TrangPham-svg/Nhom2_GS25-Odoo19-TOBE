from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from ..models.exception_resolution import EVENT_LABELS, WORKFLOW


SHORT_CONFIRMATIONS = ("accept_dw", "agree", "start", "finish", "close")


class ReceivingResolutionWizard(models.TransientModel):
    _name = "gs25.receiving.resolution.wizard"
    _description = "Thao tác phản hồi và xử lý ngoại lệ"

    case_id = fields.Many2one("gs25.receiving.exception", required=True, readonly=True, string="Hồ sơ")
    line_id = fields.Many2one("gs25.receiving.exception.line", readonly=True, string="Dòng ngoại lệ")
    plan_id = fields.Many2one("gs25.receiving.exception.plan", readonly=True, string="Phương án")
    operation = fields.Selection(list(EVENT_LABELS.items()), required=True, readonly=True, string="Thao tác")
    version = fields.Integer(readonly=True, string="Phiên bản thao tác")
    note = fields.Text(string="Nội dung và căn cứ")
    note_required = fields.Boolean(compute="_compute_confirmation_requirements")
    evidence_required = fields.Boolean(compute="_compute_confirmation_requirements")
    summary_line_id = fields.Many2one("gs25.receiving.exception.line", compute="_compute_confirmation_line")
    summary_product_id = fields.Many2one(related="summary_line_id.product_id", compute_sudo=False, string="Sản phẩm")
    summary_lot_id = fields.Many2one(related="summary_line_id.lot_id", compute_sudo=False, string="Lô hàng")
    summary_qty = fields.Float(related="plan_id.quantity", compute_sudo=False, digits="Product Unit", string="Số lượng phương án")
    summary_uom_id = fields.Many2one(related="summary_line_id.uom_id", compute_sudo=False, string="Đơn vị tính")
    source_picking_id = fields.Many2one(related="case_id.picking_id", compute_sudo=False, string="Phiếu nhập nguồn")
    execution_picking_id = fields.Many2one(related="plan_id.execution_picking_id", compute_sudo=False,
                                          string="Chứng từ thực hiện")
    execution_scrap_id = fields.Many2one(related="plan_id.execution_scrap_id", compute_sudo=False, string="Chứng từ tiêu hủy")
    replacement_receipt_id = fields.Many2one(related="plan_id.replacement_receipt_id", compute_sudo=False,
                                            string="Phiếu nhận giao bổ sung / thay thế")
    method = fields.Selection(related="plan_id.method", readonly=True)
    proposed_method = fields.Selection(
        selection=lambda self: self.env["gs25.receiving.exception.plan"]._fields["method"].selection,
        string="Phương án DW phản hồi",
    )
    quantity = fields.Float(digits="Product Unit", string="Số lượng")
    verification = fields.Selection(
        selection=lambda self: self.env["gs25.receiving.exception.plan"]._fields["verification"].selection,
        default="unknown", string="Căn cứ xác minh",
    )
    inspection_result = fields.Selection([("pass", "Đạt"), ("fail", "Không đạt")], string="Kết quả kiểm tra lại")
    ownership_verified = fields.Boolean(string="Đã xác minh nguồn và quyền sở hữu")
    evidence_ids = fields.Many2many("ir.attachment", string="Bằng chứng")
    response_line_ids = fields.One2many(
        "gs25.receiving.response.wizard.line", "wizard_id", string="Phương án theo dòng ngoại lệ",
    )
    response_source_ids = fields.Many2many(
        "gs25.receiving.exception.line", compute="_compute_response_context",
    )
    response_plan_ids = fields.Many2many(
        "gs25.receiving.exception.plan", compute="_compute_response_context", string="Phương án đã lưu",
    )

    @api.depends("operation", "plan_id.method", "plan_id.verification")
    def _compute_confirmation_requirements(self):
        for wizard in self:
            verified_execution = wizard.operation == "start" and (
                wizard.plan_id.method == "scrap" or wizard.plan_id._gs25_is_transit_return()
            )
            wizard.note_required = wizard.operation not in SHORT_CONFIRMATIONS or verified_execution
            wizard.evidence_required = (verified_execution or wizard.operation in ("reinspect", "recount_verified")
                                        or (wizard.operation == "start" and wizard.plan_id.method == "makeup"))

    @api.depends("plan_id.line_id", "line_id")
    def _compute_confirmation_line(self):
        for wizard in self:
            wizard.summary_line_id = wizard.plan_id.line_id or wizard.line_id

    @staticmethod
    def _response_line_is_started(line):
        return bool(line.proposed_method or line.quantity or line.note or line.verification != "unknown")

    @api.depends("case_id", "case_id.revision", "case_id.response_version", "case_id.line_ids.plan_ids.state", "operation")
    def _compute_response_context(self):
        for wizard in self:
            case = wizard.case_id if wizard.operation == "respond" else False
            wizard.response_source_ids = case._gs25_current_lines() if case else False
            wizard.response_plan_ids = case._gs25_rc4_proposals() if case else False

    def _submit_response(self, case, note, attachments):
        if self.create_uid != self.env.user:
            raise AccessError("Chỉ người lập bản phản hồi này được gửi phản hồi.")
        case._gs25_rc4_lock("warehouse", self.version)
        case._gs25_require_state(("verifying",))
        if any(line.create_uid != self.env.user for line in self.response_line_ids):
            raise AccessError("Chỉ dùng các dòng phương án do chính bạn lập trong bản phản hồi.")
        line_inputs = self.response_line_ids.filtered(self._response_line_is_started)
        allowed_lines = case._gs25_current_lines()
        if any(not line.line_id or line.line_id not in allowed_lines for line in line_inputs):
            raise AccessError("Dòng phản hồi không thuộc phiên bản hiện hành của hồ sơ.")
        if any(not line.proposed_method or not line.quantity or not (line.note or "").strip() for line in line_inputs):
            raise ValidationError("Điền phương án, số lượng và nội dung cho từng dòng phản hồi đang nhập.")
        for line in line_inputs:
            self.env["gs25.receiving.exception.plan"]._gs25_rc4_add(
                line.line_id, line.proposed_method, line.quantity, line.note,
                line.verification, case.resolution_version,
            )
        case._gs25_rc4_transition("respond", case.resolution_version, note, attachments)

    def action_confirm(self):
        self.ensure_one()
        self.check_access("read")
        case, line, plan = self.case_id, self.line_id, self.plan_id
        case.check_access("read")
        if (line and line.exception_id != case) or (plan and plan.line_id.exception_id != case):
            raise AccessError("Dòng ngoại lệ hoặc phương án không thuộc hồ sơ.")
        note = (self.note or "").strip()
        if not note:
            if self.note_required:
                raise ValidationError("Vui lòng nhập nội dung và căn cứ.")
            parts = [EVENT_LABELS[self.operation], case.display_name]
            if plan:
                parts.append(plan.form_title)
            note = " · ".join(parts)
        attachments = self.evidence_ids
        attachments.check_access("read")
        if any(a.res_model != self._name or a.res_id not in (0, self.id) or a.create_uid != self.env.user
               or a.public or a.access_token or a.type != "binary" or not a.file_size for a in attachments):
            raise AccessError("Chỉ dùng tệp riêng được chính bạn tải lên cho thao tác này.")
        with self.env.cr.savepoint():
            if self.operation == "respond":
                self._submit_response(case, note, attachments)
            elif self.operation in WORKFLOW:
                case._gs25_rc4_transition(self.operation, self.version, note, attachments)
            elif self.operation == "plan":
                self.env["gs25.receiving.exception.plan"]._gs25_rc4_add(
                    line, self.proposed_method, self.quantity, note, self.verification, self.version, attachments,
                )
            elif self.operation in ("withdraw", "reinspect", "start", "finish", "refresh", "recount_verified") and plan:
                if attachments and self.operation in ("withdraw", "finish", "refresh"):
                    raise ValidationError("Đính kèm chứng cứ trên phản hồi, lần kiểm tra lại hoặc lúc bắt đầu.")
                if self.operation == "withdraw":
                    plan._gs25_rc4_withdraw(self.version, note)
                elif self.operation == "reinspect":
                    plan._gs25_reinspect(self.version, note, self.inspection_result, self.ownership_verified, attachments)
                elif self.operation == "start":
                    plan._gs25_rc4_start(self.version, note, attachments)
                elif self.operation == "finish":
                    plan._gs25_rc4_finish(self.version, note)
                elif self.operation == "recount_verified":
                    plan._gs25_start_verified_recount(self.version, note, attachments)
                else:
                    plan._gs25_rc4_refresh(self.version, note)
            else:
                raise ValidationError("Thao tác chưa có dữ liệu hợp lệ.")
        return {"type": "ir.actions.act_window_close"}


class ReceivingResponseWizardLine(models.TransientModel):
    _name = "gs25.receiving.response.wizard.line"
    _description = "Dòng nhập phương án phản hồi kho tổng"

    wizard_id = fields.Many2one("gs25.receiving.resolution.wizard", required=True, ondelete="cascade")
    line_id = fields.Many2one("gs25.receiving.exception.line", required=True, string="Dòng ngoại lệ")
    product_id = fields.Many2one(related="line_id.product_id", compute_sudo=False, string="Sản phẩm")
    lot_id = fields.Many2one(related="line_id.lot_id", compute_sudo=False, string="Lô hàng")
    exception_qty = fields.Float(related="line_id.quantity", compute_sudo=False, string="Số lượng ngoại lệ")
    uom_id = fields.Many2one(related="line_id.uom_id", compute_sudo=False, string="Đơn vị")
    proposed_method = fields.Selection(
        selection=lambda self: self.env["gs25.receiving.exception.plan"]._fields["method"].selection,
        string="Phương án",
    )
    quantity = fields.Float(digits="Product Unit", string="Số lượng xử lý")
    verification = fields.Selection(
        selection=lambda self: self.env["gs25.receiving.exception.plan"]._fields["verification"].selection,
        default="unknown", required=True, string="Căn cứ xác minh",
    )
    note = fields.Text(string="Nội dung và căn cứ")

    @api.model
    def _check_response_owner(self, wizards):
        if not self.env.su:
            wizards.check_access("read")
            if not wizards or any(wizard.create_uid != self.env.user or wizard.operation != "respond" for wizard in wizards):
                raise AccessError("Chỉ sửa dòng trong bản phản hồi do chính bạn lập.")

    @api.model_create_multi
    def create(self, vals_list):
        default_wizard = self.default_get(["wizard_id"]).get("wizard_id")
        Wizard = self.env["gs25.receiving.resolution.wizard"]
        for vals in vals_list:
            self._check_response_owner(Wizard.browse(vals.get("wizard_id", default_wizard)))
        return super().create(vals_list)

    def write(self, vals):
        self._check_response_owner(self.wizard_id)
        if "wizard_id" in vals:
            self._check_response_owner(self.env["gs25.receiving.resolution.wizard"].browse(vals["wizard_id"]))
        return super().write(vals)

    def unlink(self):
        self._check_response_owner(self.wizard_id)
        return super().unlink()
