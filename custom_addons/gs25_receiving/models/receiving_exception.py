from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import html2plaintext
from odoo.tools.float_utils import float_compare

from .receiving_line import _check_quantity


ROLE = "gs25_receiving.group_receiving_"


class ReceivingUser(models.Model):
    _inherit = "res.users"

    def _gs25_receiving_case_domain(self, prefix, company_ids):
        domain = [(prefix + "company_id", "in", company_ids),
                  (prefix + "picking_id.gs25_receipt_scope", "=", True)]
        if self._gs25_inventory_role() == "dw":
            if not self.has_group(ROLE + "warehouse"):
                return [(0, "=", 1)]
            return domain + [(prefix + "central_warehouse_id.gs25_central_scope", "=", True),
                             (prefix + "central_warehouse_id.company_id", "in", company_ids),
                             (prefix + "forwarded_at", "!=", False)]
        if self.has_group(ROLE + "user"):
            return domain + [(prefix + "store_warehouse_id.gs25_store_scope", "=", True),
                             (prefix + "store_warehouse_id.company_id", "in", company_ids)]
        return [(0, "=", 1)]
EDITABLE_STATES = ("draft", "supplement")
PLAN_VIEW_STATES = ("confirmed", "sent_dw", "verifying", "answered", "handling", "closed")
SUPPLEMENT_PREFIX = "Quản lý yêu cầu bổ sung. Lý do:"


class ReceivingException(models.Model):
    _name = "gs25.receiving.exception"
    _description = "Hồ sơ ngoại lệ tiếp nhận GS25"
    _inherit = ["mail.thread"]
    _order = "id desc"

    name = fields.Char(string="Mã hồ sơ", readonly=True, copy=False, index=True)
    kind = fields.Selection([("sl", "Sai lệch số lượng"), ("kd", "Hàng không đạt")],
                            required=True, readonly=True, index=True, string="Loại hồ sơ")
    picking_id = fields.Many2one("stock.picking", required=True, readonly=True, ondelete="restrict",
                                 index=True, string="Phiếu nhập / chuyến nhận")
    proposal_id = fields.Many2one("gs25.replenishment.proposal", readonly=True, ondelete="restrict", string="Đề xuất")
    dispatch_ids = fields.Many2many("stock.picking", string="Phiếu xuất DW", readonly=True)
    company_id = fields.Many2one(related="picking_id.company_id", store=True, index=True)
    store_warehouse_id = fields.Many2one("stock.warehouse", readonly=True, ondelete="restrict", string="Cửa hàng")
    central_warehouse_id = fields.Many2one("stock.warehouse", readonly=True, ondelete="restrict", string="Kho tổng")
    owner_id = fields.Many2one("res.users", readonly=True, string="Người phụ trách")
    state = fields.Selection([
        ("draft", "Bản nháp"), ("submitted", "Chờ quản lý xác nhận"), ("supplement", "Cần bổ sung"),
        ("confirmed", "Đã xác nhận"), ("sent_dw", "Chờ phản hồi kho tổng"), ("cancelled", "Đã hủy"),
    ], default="draft", required=True, readonly=True, index=True, string="Trạng thái")
    revision = fields.Integer(readonly=True, string="Phiên bản hồ sơ")
    count_revision = fields.Integer(readonly=True, string="Lần kiểm đếm")
    quality_revision = fields.Integer(readonly=True, string="Lần QC")
    line_ids = fields.One2many("gs25.receiving.exception.line", "exception_id", string="Chi tiết và lịch sử")
    first_submitted_at = fields.Datetime(readonly=True, copy=False, string="Gửi lần đầu")
    last_submitted_by = fields.Many2one("res.users", readonly=True, string="Người gửi gần nhất")
    confirmed_by = fields.Many2one("res.users", readonly=True, string="Người xác nhận")
    confirmed_at = fields.Datetime(readonly=True, string="Xác nhận lúc")
    forwarded_by = fields.Many2one("res.users", readonly=True, string="Người chuyển DW")
    forwarded_at = fields.Datetime(readonly=True, string="Chuyển DW lúc")
    cancelled_by = fields.Many2one("res.users", readonly=True, string="Người hủy")
    cancelled_at = fields.Datetime(readonly=True, string="Hủy lúc")
    cancel_reason = fields.Text(readonly=True, string="Lý do hủy")
    supplement_reason = fields.Text(readonly=True, copy=False, string="Lý do yêu cầu bổ sung")
    supplement_request = fields.Text(compute="_compute_supplement_request", string="Yêu cầu bổ sung của quản lý")
    verified_recount_pending = fields.Boolean(readonly=True, copy=False, string="Đang kiểm đếm lại theo đối soát")
    verified_recount_revision = fields.Integer(readonly=True, copy=False, string="Lần đếm lại đã đối soát")
    submission_history = fields.Json(readonly=True, copy=False)
    can_edit = fields.Boolean(compute="_compute_actions")
    can_submit = fields.Boolean(compute="_compute_submit_actions")
    missing_submission_reason = fields.Boolean(compute="_compute_submit_actions")
    can_manage = fields.Boolean(compute="_compute_actions")
    can_cancel = fields.Boolean(compute="_compute_actions")
    stale = fields.Boolean(compute="_compute_actions", string="Kết quả nguồn đã lỗi thời")

    _unique_receipt_kind = models.Constraint("UNIQUE(picking_id, kind)", "Mỗi chuyến chỉ có một hồ sơ cho mỗi loại.")
    _unique_name = models.Constraint("UNIQUE(name)", "Mã hồ sơ đã tồn tại.")

    @api.depends("name", "kind")
    def _compute_display_name(self):
        for case in self:
            label = "SL chưa cấp mã" if case.kind == "sl" else "KĐ chưa cấp mã"
            case.display_name = case.name or "%s #%s" % (label, case.id)

    @api.depends("state", "kind", "count_revision", "quality_revision", "revision", "line_ids.revision", "picking_id.state",
                 "picking_id.gs25_inventory_completed", "picking_id.gs25_count_revision", "picking_id.gs25_count_state",
                 "picking_id.gs25_quality_revision", "picking_id.gs25_quality_state")
    @api.depends_context("uid")
    def _compute_actions(self):
        for case in self:
            current_lines = case._gs25_current_lines()
            case.stale = not case._gs25_source_current()
            case.can_manage = self.env.user.has_group(ROLE + "manager")
            case.can_cancel = (case.can_manage and not case.stale and case.state in (
                "draft", "submitted", "supplement", "confirmed",
            ) and not current_lines)
            case.can_edit = (
                bool(current_lines) and not case.stale and case.state in EDITABLE_STATES
                and self.env.user.has_group(ROLE + "user")
                and (case.picking_id.state not in ("done", "cancel") or case.picking_id.gs25_inventory_completed)
            )

    @api.depends("can_edit", "owner_id", "line_ids.reason", "line_ids.quality_reason_ids", "line_ids.revision")
    @api.depends_context("uid")
    def _compute_submit_actions(self):
        for case in self:
            case.can_submit = case.can_edit and case.owner_id == self.env.user
            case.missing_submission_reason = any(line.reason_missing for line in case._gs25_current_lines())

    @api.depends("state", "supplement_reason", "message_ids.body")
    def _compute_supplement_request(self):
        for case in self:
            request = case.supplement_reason
            if case.state == "supplement" and not request:
                # Older hồ sơ only recorded the manager's request in its chatter.
                for message in case.message_ids.sorted("id", reverse=True):
                    text = html2plaintext(message.body or "").strip()
                    if text.startswith(SUPPLEMENT_PREFIX):
                        request = text.removeprefix(SUPPLEMENT_PREFIX).strip()
                        break
            case.supplement_request = request if case.state == "supplement" else False

    def _gs25_source_current(self):
        self.ensure_one()
        picking = self.picking_id
        return (
            picking.gs25_count_state == "confirmed" and self.count_revision == picking.gs25_count_revision
            and (self.kind == "sl" or (
                picking.gs25_quality_state == "confirmed" and self.quality_revision == picking.gs25_quality_revision
            ))
        )

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError("Hồ sơ chỉ được lập từ kết quả kiểm đếm hoặc QC đã xác nhận.")

    def write(self, vals):
        raise AccessError("Dùng thao tác nghiệp vụ để thay đổi hồ sơ ngoại lệ.")

    def unlink(self):
        raise AccessError("Hồ sơ ngoại lệ được giữ để truy xuất lịch sử.")

    @api.model
    def _gs25_create_case(self, picking, kind):
        clean = self.sudo().with_context({}, mail_create_nosubscribe=True, mail_create_nolog=True)
        return super(ReceivingException, clean).create({
            "picking_id": picking.id, "kind": kind, "proposal_id": picking.sudo().gs25_proposal_id.id,
            "dispatch_ids": [Command.set(picking.sudo().gs25_dispatch_ids.ids)],
            "company_id": picking.company_id.id, "store_warehouse_id": picking.gs25_receipt_warehouse_id.id,
            "central_warehouse_id": picking.gs25_dispatch_warehouse_id.id, "owner_id": picking.gs25_received_by.id,
        })

    def _gs25_update(self, vals):
        return super(ReceivingException, self.sudo()).write(vals)

    def _gs25_lock(self, manager=False):
        group = "manager" if manager else "user"
        if not self.env.user.has_group(ROLE + group):
            raise AccessError("Bạn không có quyền thao tác hồ sơ này.")
        self.check_access("read")
        self.picking_id._gs25_lock_receiving(manager=manager, allow_posted=True)
        self.invalidate_recordset()
        self.check_access("read")

    def _gs25_touch_receipt(self):
        self.picking_id._gs25_write_receipt({"write_date": fields.Datetime.now()})

    def _gs25_require_state(self, states, current=True):
        self.ensure_one()
        if self.state not in states:
            raise ValidationError("Trạng thái hồ sơ không cho phép thao tác này.")
        if current and not self._gs25_source_current():
            raise ValidationError("Hồ sơ đã lỗi thời. Cần xác nhận kết quả kiểm đếm hoặc QC hiện hành.")

    def _gs25_current_lines(self):
        self.ensure_one()
        return self.line_ids.filtered(lambda line: line.revision == self.revision)

    def _gs25_sync(self, picking, kind, snapshots):
        # Bên gọi đã khóa và cập nhật picking trong giao dịch chốt kết quả.
        case = self.sudo().search([("picking_id", "=", picking.id), ("kind", "=", kind)])
        if case and case._gs25_source_current():
            return
        if not snapshots and (not case or case.state == "cancelled"):
            return
        verified_recount = bool(case and case.verified_recount_pending)
        if case and case.forwarded_at and not verified_recount:
            raise ValidationError("Kết quả đã chuyển DW phải được điều chỉnh theo quy trình đối soát.")
        case = case or self._gs25_create_case(picking, kind)
        revision = case.revision + 1
        vals = {
            "revision": revision, "count_revision": picking.gs25_count_revision,
            "quality_revision": picking.gs25_quality_revision if kind == "kd" else 0,
            "confirmed_by": False, "confirmed_at": False, "cancelled_by": False,
            "cancelled_at": False, "cancel_reason": False,
        }
        if snapshots:
            vals["state"] = "supplement" if case.first_submitted_at else "draft"
            self.env["gs25.receiving.exception.line"]._gs25_create_snapshot([
                dict(snapshot, exception_id=case.id, revision=revision) for snapshot in snapshots
            ])
        else:
            vals.update(state="supplement" if case.first_submitted_at else "draft")
        if verified_recount:
            vals["verified_recount_pending"] = False
            vals["verified_recount_revision"] = picking.gs25_count_revision if not snapshots else 0
            if snapshots:
                vals.update(forwarded_at=False, forwarded_by=False, agreed_at=False, dw_responded_at=False,
                            dw_received_at=False, response_due_at=False, resolution_due_at=False)
            else:
                vals["state"] = "handling"
        case._gs25_update(vals)
        case.with_user(self.env.uid)._gs25_log(
            "Đã đồng bộ phiên bản %s từ kết quả nguồn. Kết quả các phiên bản trước vẫn được lưu." % revision
        )

    def _gs25_log(self, message):
        return self.sudo().with_context(mail_post_autofollow=False).message_post(
            body=message, author_id=self.env.user.partner_id.id, subtype_xmlid="mail.mt_note",
        )

    def message_post(self, **kwargs):
        if not self.env.su:
            self.check_access("read")
            raise AccessError("Lịch sử hồ sơ chỉ ghi nhận thông qua thao tác nghiệp vụ.")
        return super().message_post(**kwargs)

    def message_subscribe(self, partner_ids=None, subtype_ids=None):
        if not self.env.su:
            raise AccessError("Người nhận thông báo được xác định theo quyền trên hồ sơ.")
        return super().message_subscribe(partner_ids=partner_ids, subtype_ids=subtype_ids)

    def message_notify(self, **kwargs):
        if not self.env.su:
            raise AccessError("Chỉ gửi thông báo từ thao tác nghiệp vụ trên hồ sơ.")
        return super().message_notify(**kwargs)

    def _gs25_notification_users(self, role):
        users = self.env.ref(ROLE + role).sudo().all_user_ids.filtered(
            lambda user: user.active and not user.share and self.company_id in user.company_ids
            and (role == "warehouse" or user._gs25_inventory_role() != "dw")
        )
        users = users.filtered(
            lambda user: self.with_user(user).with_context(allowed_company_ids=[self.company_id.id]).has_access("read")
        )
        if role == "user":
            users &= self.owner_id | self.last_submitted_by
        return users

    def _gs25_notify(self, role, subject, detail=None):
        self._gs25_notify_users(self._gs25_notification_users(role), subject, detail=detail)

    def _gs25_notify_users(self, users, subject, detail=None):
        if users:
            action = self.env.ref("gs25_receiving.action_exception_sl" if self.kind == "sl"
                                  else "gs25_receiving.action_exception_kd")
            self.sudo().with_context(mail_notify_force_send=False).message_notify(
                partner_ids=users.partner_id.ids, author_id=self.env.ref("base.partner_root").id,
                subject=subject,
                body=Markup('<p>%s · %s · %s</p>%s<p><a href="/odoo/action-%s/%s">Xem hồ sơ</a></p>') % (
                    subject, self.display_name, self.picking_id.name,
                    Markup("<p>%s</p>") % detail if detail else "", action.id, self.id,
                ),
            )

    def _gs25_validate_submission(self):
        lines = self._gs25_current_lines()
        if not lines:
            raise ValidationError("Kết quả hiện hành không còn sai lệch. Hãy hủy hồ sơ và lưu lý do.")
        if any(line.reason_missing for line in lines):
            raise ValidationError("Cần ghi lý do trên từng dòng ngoại lệ.")

    def action_submit(self):
        self._gs25_lock()
        if self.owner_id != self.env.user:
            raise AccessError("Chỉ người phụ trách hồ sơ được gửi hoặc gửi lại cho quản lý.")
        self._gs25_require_state(EDITABLE_STATES)
        self._gs25_validate_submission()
        first = not self.first_submitted_at
        submission = {
            "revision": self.revision, "user_id": self.env.uid, "date": fields.Datetime.to_string(fields.Datetime.now()),
            "count_video_ids": self.gs25_submitted_video_ids.ids,
            "qc_evidence_ids": self.gs25_submitted_qc_ids.ids,
            "lines": [{
                "id": line.id, "reason": line.reason, "note": line.note, "evidence_ids": line.evidence_ids.ids,
                "plans": [{"method": plan.method, "quantity": plan.quantity, "note": plan.note}
                          for plan in line.plan_ids],
            } for line in self._gs25_current_lines()],
        }
        vals = {"state": "submitted", "last_submitted_by": self.env.uid,
                "submission_history": [*(self.submission_history or []), submission]}
        if first:
            code = self.env["ir.sequence"].sudo().with_company(self.company_id).next_by_code("gs25.receiving." + self.kind)
            if not code:
                raise ValidationError("Thiếu cấu hình bộ đếm hồ sơ ngoại lệ.")
            vals.update(name=code, first_submitted_at=fields.Datetime.now())
        self._gs25_update(vals)
        self._gs25_touch_receipt()
        self._gs25_log("Đã gửi quản lý xác nhận." if first else "Đã gửi lại hồ sơ sau khi bổ sung.")
        self._gs25_notify("manager", "GS25 - Hồ sơ chờ xác nhận" if first else "GS25 - Hồ sơ được gửi lại")

    def action_confirm(self):
        self._gs25_lock(manager=True)
        self._gs25_require_state(("submitted",))
        self._gs25_validate_submission()
        self._gs25_update({"state": "confirmed", "confirmed_by": self.env.uid, "confirmed_at": fields.Datetime.now()})
        self._gs25_touch_receipt()
        self._gs25_log("Quản lý đã xác nhận hồ sơ.")

    def action_forward(self):
        self._gs25_lock(manager=True)
        self._gs25_require_state(("confirmed",))
        self._gs25_update({"state": "sent_dw", "forwarded_by": self.env.uid, "forwarded_at": fields.Datetime.now()})
        self._gs25_touch_receipt()
        self._gs25_log("Đã chuyển kho tổng. Hồ sơ đang chờ phản hồi.")
        self._gs25_notify("warehouse", "GS25 - Hồ sơ chờ kho tổng phản hồi")

    def _gs25_apply_reason(self, operation, reason):
        self._gs25_lock(manager=True)
        reason = (reason or "").strip()
        if not reason:
            raise ValidationError("Vui lòng nhập lý do.")
        if operation == "supplement":
            self._gs25_require_state(("submitted",))
            self._gs25_update({"state": "supplement", "supplement_reason": reason})
            self._gs25_log(Markup("%s %s") % (SUPPLEMENT_PREFIX, reason))
            self._gs25_notify("user", "GS25 - Hồ sơ cần bổ sung", detail=reason)
        elif operation == "cancel":
            self._gs25_require_state(("draft", "submitted", "supplement", "confirmed"))
            if self._gs25_current_lines():
                raise ValidationError("Vẫn còn nghĩa vụ từ kết quả hiện hành. Hãy kiểm tra lại kết quả nguồn.")
            self._gs25_update({
                "state": "cancelled", "cancelled_by": self.env.uid, "cancelled_at": fields.Datetime.now(),
                "cancel_reason": reason,
            })
            self._gs25_log(Markup("Đã hủy hồ sơ. Lý do: %s") % reason)
        else:
            raise ValidationError("Thao tác hồ sơ không hợp lệ.")
        self._gs25_touch_receipt()

    def _gs25_reason_wizard(self, operation):
        self._gs25_lock(manager=True)
        if operation == "supplement":
            self._gs25_require_state(("submitted",))
        else:
            self._gs25_require_state(("draft", "submitted", "supplement", "confirmed"))
        return {
            "type": "ir.actions.act_window", "name": "Lý do thao tác hồ sơ",
            "res_model": "gs25.receiving.exception.reason", "view_mode": "form", "target": "new",
            "context": {"default_exception_id": self.id, "default_operation": operation},
        }

    def action_supplement(self):
        return self._gs25_reason_wizard("supplement")

    def action_cancel(self):
        return self._gs25_reason_wizard("cancel")

    def action_receipt(self):
        self.ensure_one()
        self.check_access("read")
        self.picking_id.check_access("read")
        return {"type": "ir.actions.act_window", "name": "Phiếu tiếp nhận",
                "res_model": "stock.picking", "res_id": self.picking_id.id, "view_mode": "form",
                "views": [(self.env.ref("gs25_receiving.view_receiving_picking_form").id, "form")]}

    def action_dx(self):
        self.ensure_one()
        self.check_access("read")
        return self.picking_id.action_gs25_open_dx()

    def action_dispatch(self):
        self.ensure_one()
        self.check_access("read")
        return self.picking_id.action_gs25_open_dispatch()

    def action_related(self):
        self.ensure_one()
        self.check_access("read")
        return self.picking_id.action_gs25_exceptions()

    def action_lines(self):
        self.ensure_one()
        self.check_access("read")
        return {"type": "ir.actions.act_window", "name": "Chi tiết và lịch sử ngoại lệ",
                "res_model": "gs25.receiving.exception.line", "view_mode": "list,form",
                "domain": [("exception_id", "=", self.id)]}

    def action_counts(self):
        self.ensure_one()
        self.check_access("read")
        action = self.picking_id.action_gs25_count_lines()
        action["domain"].append(("revision", "=", self.count_revision))
        return action

    def action_quality(self):
        self.ensure_one()
        self.check_access("read")
        action = self.picking_id.action_gs25_quality_lines()
        action["domain"].append(("revision", "=", self.quality_revision))
        return action


class ReceivingExceptionLine(models.Model):
    _name = "gs25.receiving.exception.line"
    _description = "Dòng ngoại lệ tiếp nhận GS25"
    _order = "revision desc, id"
    _rec_name = "product_id"

    exception_id = fields.Many2one("gs25.receiving.exception", required=True, ondelete="restrict", index=True,
                                  readonly=True, string="Hồ sơ")
    revision = fields.Integer(required=True, readonly=True, string="Phiên bản")
    count_line_id = fields.Many2one("gs25.receiving.count.line", required=True, readonly=True, ondelete="restrict",
                                   string="Dòng kiểm đếm")
    quality_line_id = fields.Many2one("gs25.receiving.quality.line", readonly=True, ondelete="restrict", string="Dòng QC")
    source_move_line_id = fields.Many2one(related="count_line_id.source_move_line_id", string="Dòng xuất nguồn")
    kind = fields.Selection([
        ("shortage", "Thiếu hàng"), ("excess", "Thừa hàng"), ("wrong", "Sai sản phẩm"),
        ("extra", "Hàng ngoài danh sách"), ("quality", "Không đạt hoặc chờ xác minh"),
    ], required=True, readonly=True, string="Ngoại lệ")
    product_id = fields.Many2one("product.product", required=True, readonly=True, ondelete="restrict", string="Sản phẩm")
    expected_product_id = fields.Many2one(related="count_line_id.expected_product_id", string="Sản phẩm dự kiến")
    uom_id = fields.Many2one("uom.uom", required=True, readonly=True, ondelete="restrict", string="Đơn vị ngoại lệ")
    expected_uom_id = fields.Many2one(related="count_line_id.expected_uom_id", string="Đơn vị DW xuất")
    lot_id = fields.Many2one("stock.lot", readonly=True, ondelete="restrict", string="Lô đã xác minh")
    observed_lot = fields.Char(readonly=True, string="Lô quan sát")
    expiration_snapshot = fields.Datetime(readonly=True, string="HSD tại lúc QC")
    ordered_qty = fields.Float(related="count_line_id.ordered_qty", string="Đặt trên DX")
    dx_unshipped_qty = fields.Float(related="count_line_id.dx_unshipped_qty", string="Lượng DX chưa bàn giao")
    shipped_qty = fields.Float(related="count_line_id.shipped_qty", string="DW xuất theo chứng từ chuyến")
    counted_qty = fields.Float(related="count_line_id.counted_qty", string="NVT thực đếm")
    accepted_qty = fields.Float(related="quality_line_id.accepted_qty", string="QC đạt dự kiến")
    failed_qty = fields.Float(related="quality_line_id.failed_qty", string="Không đạt")
    verification_qty = fields.Float(related="quality_line_id.verification_qty", string="Chờ xác minh")
    quantity = fields.Float(required=True, readonly=True, digits="Product Unit", string="Số lượng ngoại lệ")
    recorded_by = fields.Many2one("res.users", readonly=True, string="Người ghi nhận kết quả nguồn")
    recorded_at = fields.Datetime(readonly=True, string="Thời điểm ghi nhận")
    split_quality_reason_ids = fields.Many2many("gs25.receiving.quality.reason", readonly=True,
                                                string="Nguyên nhân theo nhóm QC")
    quality_reason_ids = fields.Many2many("gs25.receiving.quality.reason", compute="_compute_quality_reason_ids",
                                           compute_sudo=True, string="Lý do QC")
    source_note = fields.Text(readonly=True, string="Ghi chú của kết quả nguồn")
    source_evidence_ids = fields.Many2many(related="quality_line_id.evidence_ids", string="Tệp bằng chứng QC")
    reason = fields.Char(string="Lý do hồ sơ")
    manager_supplement_request = fields.Text(related="exception_id.supplement_request", compute_sudo=False,
                                             string="Yêu cầu bổ sung của quản lý")
    note = fields.Text(string="Giải trình bổ sung")
    evidence_ids = fields.Many2many("ir.attachment", string="Tệp bằng chứng bổ sung")
    hold_kind = fields.Selection([("rejected", "Hàng không đạt"), ("verify", "Hàng chờ xác minh")],
                                 readonly=True, string="Loại cách ly")
    isolated_qty = fields.Float(readonly=True, digits="Product Unit", string="Đã tách riêng vật lý")
    isolated_by = fields.Many2one("res.users", readonly=True, string="Người tách riêng")
    isolated_at = fields.Datetime(readonly=True, string="Thời điểm tách riêng")
    isolated_note = fields.Text(readonly=True, string="Ghi chú cách ly")
    isolation_evidence_ids = fields.Many2many(
        "ir.attachment", "gs25_exception_isolation_attachment_rel", "line_id", "attachment_id",
        readonly=True, string="Bằng chứng cách ly",
    )
    stock_isolation_state = fields.Selection([("pending", "Chưa ghi nhận tồn Odoo"), ("done", "Đã điều chuyển tồn")],
                                             default="pending", readonly=True, string="Điều chuyển cách ly")
    overlap_status = fields.Selection([
        ("none", "Không liên quan SL"), ("pending", "Cần xác minh phần trùng"),
        ("verified", "Đã xác minh phần trùng"),
    ], readonly=True, default="none", string="Đối chiếu với SL")
    overlap_qty = fields.Float(readonly=True, digits="Product Unit", string="Lượng trùng đã xác minh")
    plan_ids = fields.One2many("gs25.receiving.exception.plan", "line_id", string="Phương án đề xuất")
    allocated_qty = fields.Float(compute="_compute_quantities", digits="Product Unit", string="Đã phân bổ phương án")
    unallocated_qty = fields.Float(compute="_compute_quantities", digits="Product Unit", string="Chưa phân bổ")
    executed_qty = fields.Float(compute="_compute_quantities", digits="Product Unit", string="Đã thực hiện")
    remaining_qty = fields.Float(compute="_compute_quantities", digits="Product Unit", string="Còn phải xử lý")
    can_edit = fields.Boolean(compute="_compute_line_actions")
    can_isolate = fields.Boolean(compute="_compute_line_actions")
    can_adjust_isolation = fields.Boolean(compute="_compute_line_actions")
    can_plan = fields.Boolean(compute="_compute_line_actions")
    can_view_plans = fields.Boolean(compute="_compute_line_actions")
    reason_missing = fields.Boolean(compute="_compute_reason_missing", string="Thiếu lý do bắt buộc")

    @api.depends("reason", "quality_reason_ids")
    def _compute_reason_missing(self):
        for line in self:
            line.reason_missing = not (line.reason or "").strip() and not line.quality_reason_ids

    @api.depends("split_quality_reason_ids", "quality_line_id.reason_ids")
    def _compute_quality_reason_ids(self):
        for line in self:
            line.quality_reason_ids = line.split_quality_reason_ids or line.quality_line_id.reason_ids

    _unique_source_bucket = models.UniqueIndex(
        "(exception_id, revision, count_line_id, COALESCE(hold_kind, ''))",
        "Một dòng nguồn chỉ được ghi một lần cho mỗi nhóm trong phiên bản hồ sơ.",
    )

    @api.depends("product_id.display_name", "kind")
    def _compute_display_name(self):
        labels = dict(self._fields["kind"].selection)
        for line in self:
            line.display_name = " · ".join(filter(None, (line.product_id.display_name, labels.get(line.kind)))) or "Dòng ngoại lệ"

    @api.depends("quantity", "plan_ids.quantity", "plan_ids.executed_qty", "plan_ids.state", "plan_ids.origin", "plan_ids.method",
                 "exception_id.forwarded_at")
    def _compute_quantities(self):
        for line in self:
            plans = line.plan_ids.filtered(
                lambda plan: line.kind != "shortage" or plan.origin != "dw" or plan.method != "makeup"
            )
            active = plans.filtered(lambda plan: plan.state != "superseded" and (
                plan.origin == "dw" if line.exception_id.forwarded_at else plan.origin == "store"
            ))
            allocated = sum(active.mapped("quantity"))
            executed = sum(plans.mapped("executed_qty"))
            line.allocated_qty = line.uom_id.round(allocated)
            line.executed_qty = line.uom_id.round(executed)
            line.unallocated_qty = line.uom_id.round(line.quantity - allocated)
            line.remaining_qty = line.uom_id.round(line.quantity - executed)

    @api.depends("exception_id.can_edit", "exception_id.can_manage", "exception_id.stale", "exception_id.revision",
                 "exception_id.picking_id.gs25_inventory_completed",
                 "exception_id.state", "revision", "hold_kind", "quantity", "isolated_qty", "uom_id.rounding")
    @api.depends_context("uid")
    def _compute_line_actions(self):
        for line in self:
            case = line.exception_id
            current = line.revision == case.revision and not case.stale
            line.can_edit = current and case.can_edit
            can_record_isolation = current and bool(line.hold_kind) and not case.picking_id.gs25_inventory_completed \
                and case.state in (*EDITABLE_STATES, "submitted", "confirmed") \
                and self.env.user.has_group(ROLE + "user")
            complete = can_record_isolation and line.uom_id.compare(line.isolated_qty, line.quantity) >= 0
            line.can_isolate = can_record_isolation and not complete
            line.can_adjust_isolation = complete
            line.can_plan = current and case.can_manage and case.state in (*EDITABLE_STATES, "confirmed")
            line.can_view_plans = case.state in PLAN_VIEW_STATES

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError("Chỉ sinh dòng ngoại lệ từ kết quả nguồn đã xác nhận.")

    @api.model
    def _gs25_create_snapshot(self, vals_list):
        return super(ReceivingExceptionLine, self.sudo().with_context({})).create(vals_list)

    def unlink(self):
        raise AccessError("Không xóa lịch sử ngoại lệ.")

    def _gs25_write_posted_isolation(self, vals):
        return super(ReceivingExceptionLine, self).write(vals)

    def write(self, vals):
        if vals.keys() - {"reason", "note", "evidence_ids"}:
            raise AccessError("Không sửa kết quả nguồn, cách ly, số lượng hoặc lịch sử hồ sơ.")
        self.check_access("write")
        cases = self.exception_id
        cases._gs25_lock()
        self.invalidate_recordset()
        if any(not line.can_edit for line in self):
            raise ValidationError("Chỉ bổ sung dòng hồ sơ hiện hành đang mở.")
        if "evidence_ids" in vals:
            self.ensure_one()
            for command in vals["evidence_ids"]:
                if command[0] not in (Command.LINK, Command.UNLINK, Command.CLEAR, Command.SET):
                    raise AccessError("Hãy dùng trường tải lên để đính kèm bằng chứng.")
                ids = command[2] if command[0] == Command.SET else [command[1]] if command[0] == Command.LINK else []
                attachments = self.env["ir.attachment"].browse(ids)
                attachments.check_access("read")
                if any(
                    a.public or a.access_token or not (
                        (a.res_model == self._name and a.res_id == self.id)
                        or (a in self.evidence_ids and a.gs25_count_video
                            and a.res_model == self.exception_id._name and a.res_id == self.exception_id.id)
                    )
                    for a in attachments
                ):
                    raise AccessError("Chỉ liên kết tệp riêng đã tải lên cho chính dòng hồ sơ này.")
        result = super().write(vals)
        cases._gs25_touch_receipt()
        for case in cases:
            case._gs25_log("Đã cập nhật lý do, giải trình hoặc tệp bằng chứng của dòng ngoại lệ.")
        return result

    def action_isolate(self):
        return self._gs25_open_isolation(False)

    def action_adjust_isolation(self):
        return self._gs25_open_isolation(True)

    def _gs25_open_isolation(self, adjust):
        self.ensure_one()
        self.check_access("read")
        self.exception_id._gs25_lock()
        self.invalidate_recordset()
        if not (self.can_adjust_isolation if adjust else self.can_isolate):
            raise ValidationError("Không còn thao tác cách ly này trên dòng hiện hành. Hãy mở lại hồ sơ.")
        return {
            "type": "ir.actions.act_window", "name": "Điều chỉnh cách ly vật lý" if adjust else "Ghi nhận cách ly vật lý",
            "res_model": "gs25.receiving.isolation", "view_mode": "form", "target": "new",
            "context": {"default_line_id": self.id, "default_quantity": self.isolated_qty if adjust else self.quantity,
                        "default_is_adjustment": adjust, "default_overlap_known": self.overlap_status == "verified",
                        "default_overlap_qty": self.overlap_qty},
        }

    def action_plans(self):
        self.ensure_one()
        self.check_access("read")
        if not self.can_view_plans:
            raise ValidationError("Chỉ mở phương án xử lý sau khi quản lý xác nhận hồ sơ.")
        list_view = "view_exception_plan_list" if self.can_plan else "view_exception_plan_list_readonly"
        form_view = "view_exception_plan_form" if self.can_plan else "view_exception_plan_readonly"
        return {"type": "ir.actions.act_window", "name": "Phương án đề xuất",
                "res_model": "gs25.receiving.exception.plan", "view_mode": "list,form",
                "views": [(self.env.ref("gs25_receiving." + list_view).id, "list"),
                          (self.env.ref("gs25_receiving." + form_view).id, "form")],
                "domain": [("line_id", "=", self.id)], "context": {"default_line_id": self.id}}

    def action_edit_explanation(self):
        self.ensure_one()
        self.check_access("write")
        self.exception_id._gs25_lock()
        self.invalidate_recordset()
        if not self.can_edit:
            raise ValidationError("Chỉ bổ sung dòng hồ sơ hiện hành đang mở.")
        return {"type": "ir.actions.act_window", "name": "Bổ sung lý do và bằng chứng", "target": "current",
                "res_model": self._name, "res_id": self.id, "view_mode": "form",
                "views": [(self.env.ref("gs25_receiving.view_exception_line_explanation_form").id, "form")]}

    def _gs25_isolate(self, quantity, note, overlap_known, overlap, evidence=None, *, adjust=False):
        self.ensure_one()
        self.check_access("read")
        case = self.exception_id
        case._gs25_lock()
        self.invalidate_recordset()
        if not (self.can_adjust_isolation if adjust else self.can_isolate):
            raise ValidationError("Dòng cách ly đã ghi đủ, đã khóa hoặc kết quả nguồn lỗi thời. Hãy mở lại hồ sơ.")
        _check_quantity(quantity, self.uom_id)
        _check_quantity(overlap, self.uom_id)
        if not quantity or float_compare(quantity, self.quantity, precision_rounding=self.uom_id.rounding) > 0:
            raise ValidationError("Số lượng tách riêng phải dương và không vượt số lượng KĐ của dòng.")
        if self.isolated_qty and not (note or "").strip():
            raise ValidationError("Cần giải trình khi cập nhật một lần ghi nhận cách ly.")
        vals = {"isolated_qty": quantity, "isolated_note": note, "isolated_by": self.env.uid,
                "isolated_at": fields.Datetime.now()}
        if evidence:
            vals["isolation_evidence_ids"] = [Command.link(attachment.id) for attachment in evidence]
        if self.overlap_status != "none":
            if overlap_known:
                source = self.count_line_id
                excess = source.difference_qty if source.result == "excess" else source.counted_qty
                minimum = max(0, self.quantity + excess - source.counted_qty)
                maximum = min(self.quantity, excess)
                others = (case._gs25_current_lines() - self).filtered(
                    lambda line: line.count_line_id == source and line.overlap_status == "verified"
                )
                maximum = min(maximum, max(0, excess - sum(others.mapped("overlap_qty"))))
                if (float_compare(overlap, minimum, precision_rounding=self.uom_id.rounding) < 0
                        or float_compare(overlap, maximum, precision_rounding=self.uom_id.rounding) > 0):
                    raise ValidationError("Lượng giao nhau giữa SL và KĐ không phù hợp số lượng thực đếm.")
                if not (note or "").strip():
                    raise ValidationError("Cần ghi căn cứ khi xác minh lượng giao nhau giữa SL và KĐ.")
                vals.update(overlap_status="verified", overlap_qty=overlap)
            elif self.overlap_status == "verified":
                raise ValidationError("Hãy nhập lại lượng giao nhau đã xác minh hoặc cập nhật có giải trình.")
        elif overlap_known or overlap:
            raise ValidationError("Dòng này không có lượng SL cần đối chiếu.")
        previous = self.isolated_qty
        if (not self.uom_id.compare(previous, quantity)
                and vals.get("overlap_status", self.overlap_status) == self.overlap_status
                and not self.uom_id.compare(vals.get("overlap_qty", self.overlap_qty), self.overlap_qty)
                and not (evidence and evidence - self.isolation_evidence_ids)):
            raise ValidationError("Không có thay đổi về lượng cách ly, lượng giao nhau hoặc bằng chứng.")
        super(ReceivingExceptionLine, self.sudo()).write(vals)
        case._gs25_touch_receipt()
        case._gs25_log(Markup("Cách ly vật lý dòng %s: %s → %s %s. Ghi chú: %s") % (
            self.id, previous, quantity, self.uom_id.name, note or "",
        ))


class ReceivingEvidence(models.Model):
    _inherit = "ir.attachment"

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            defaults = self.default_get(["res_model", "res_id", "public", "access_token"])
            for vals in vals_list:
                target = dict(defaults, **vals)
                if target.get("res_model") == "gs25.receiving.exception.event":
                    raise AccessError("Bằng chứng phản hồi phải được ghi qua thao tác xử lý hồ sơ.")
                if target.get("res_model") == "gs25.receiving.exception.line":
                    line = self.env[target["res_model"]].browse(target.get("res_id")).exists()
                    if not line or target.get("public") or target.get("access_token"):
                        raise AccessError("Bằng chứng ngoại lệ phải là tệp riêng trên một dòng đã lưu.")
                    line.exception_id._gs25_lock()
                    line.invalidate_recordset()
                    if not line.can_edit:
                        raise AccessError("Chỉ tải lên bằng chứng trên dòng hồ sơ hiện hành đang bổ sung.")
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and (
            vals.get("res_model") in ("gs25.receiving.exception.line", "gs25.receiving.exception.event")
            or self.sudo().filtered(lambda attachment: attachment.res_model in (
                "gs25.receiving.exception.line", "gs25.receiving.exception.event",
            ))
        ):
            raise AccessError("Tệp bằng chứng ngoại lệ đã lưu không được thay đổi. Hãy bổ sung tệp mới.")
        return super().write(vals)

    def unlink(self):
        if not self.env.su and self.sudo().filtered(
            lambda attachment: attachment.res_model in ("gs25.receiving.exception.line", "gs25.receiving.exception.event")
        ):
            raise AccessError("Giữ tệp bằng chứng ngoại lệ để truy xuất lịch sử.")
        return super().unlink()
