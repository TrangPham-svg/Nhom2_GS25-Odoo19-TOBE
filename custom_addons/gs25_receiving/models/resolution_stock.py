from contextvars import ContextVar

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, ValidationError

from odoo.addons.gs25_replenishment.models.access_scope import native_inventory_operation

from .receipt_stock import _lock_stock_records, _native_execution, _stock_execution
from .receiving_exception import ROLE


PHYSICAL = ("return", "scrap", "release")
SUPPLY = ("makeup", "replace")
_authorized_scrap = ContextVar("gs25_authorized_quarantine_scrap", default=False)


def _check_quarantine_sources(locations):
    if not locations:
        return
    ancestors = {int(node) for loc in locations.sudo() for node in (loc.parent_path or "").split("/") if node}
    env = locations.env
    configs = env["gs25.receiving.quarantine.config"].sudo().search([("root_id", "in", list(ancestors))], limit=1)
    used = configs or env["stock.picking"].sudo().search_count([
        ("gs25_inventory_destination", "=", "quarantine"), ("state", "=", "done"),
        ("location_dest_id", "in", list(ancestors)),
    ], limit=1)
    if configs or used:
        raise AccessError("Chỉ xử lý tồn từ vị trí cách ly qua phương án Receiving đã được phép.")


def _authorized_stock_operation(picking, scrap):
    return ((picking.id in _stock_execution.get() and picking.gs25_resolution_plan_id)
            or bool(scrap and scrap.id == _authorized_scrap.get())
            or getattr(picking, "_gs25_dc_native_allowed", lambda: False)()
            or getattr(scrap, "_gs25_dc_native_allowed", lambda: False)())


class StockPicking(models.Model):
    _inherit = "stock.picking"

    gs25_resolution_plan_id = fields.Many2one(
        "gs25.receiving.exception.plan", readonly=True, index=True, copy=False, ondelete="restrict",
        string="Phương án ngoại lệ",
    )
    gs25_resolution_kind = fields.Selection([
        ("return", "Trả DW"), ("release", "Giải phóng"), ("replace_out", "Xuất thay thế"), ("replace_in", "Nhận thay thế"),
        ("makeup_out", "Xuất bổ sung"), ("makeup_in", "Nhận bổ sung"),
    ], readonly=True, copy=False)

    def _gs25_receiving_protected_fields(self):
        return super()._gs25_receiving_protected_fields() | {"gs25_resolution_plan_id", "gs25_resolution_kind"}

    def _gs25_is_managed_stock(self):
        self.ensure_one()
        return bool(self.gs25_resolution_plan_id and self.gs25_resolution_kind in (
            "return", "release", "replace_out", "makeup_out",
        )) \
            or super()._gs25_is_managed_stock()

    def action_cancel(self):
        if self.sudo().filtered(lambda p: p.gs25_resolution_plan_id and p.state not in ("done", "cancel")
                                and p.id not in _stock_execution.get()):
            raise ValidationError("Chứng từ thuộc phương án đang hiệu lực. Cần đối chiếu từ hồ sơ ngoại lệ.")
        return super().action_cancel()


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    def _gs25_rc4_locked_move_lines(self):
        return self.sudo().filtered(lambda line: line.state == "done" and line.picking_id.gs25_resolution_plan_id
                                    and line.picking_id.id not in _stock_execution.get())

    @api.model_create_multi
    def create(self, vals_list):
        Move = self.env["stock.move"].sudo()
        Location = self.env["stock.location"].sudo()
        for vals in vals_list:
            move = Move.browse(vals.get("move_id", self.env.context.get("default_move_id")))
            if (move.state == "done" or vals.get("state") == "done") and not _authorized_stock_operation(
                move.picking_id, move.scrap_id,
            ):
                _check_quarantine_sources(Location.browse(vals.get("location_id")) or move.location_id)
        return super().create(vals_list)

    def write(self, vals):
        if {"quantity", "lot_id", "lot_name", "location_id", "location_dest_id", "product_id", "product_uom_id",
            "owner_id", "package_id", "result_package_id", "picking_id", "move_id"} & vals.keys():
            if self._gs25_rc4_locked_move_lines():
                raise AccessError("Không thay đổi dòng chứng từ đã thực hiện của phương án ngoại lệ.")
            unmanaged = self.sudo().filtered(lambda line: line.state == "done" and not _authorized_stock_operation(
                line.picking_id, line.move_id.scrap_id,
            ))
            _check_quarantine_sources(unmanaged.location_id)
        return super().write(vals)

    def unlink(self):
        if self._gs25_rc4_locked_move_lines():
            raise AccessError("Giữ dòng chứng từ xử lý ngoại lệ đã hoàn tất.")
        return super().unlink()

    def _action_done(self):
        unmanaged = self.sudo().filtered(lambda line: not _authorized_stock_operation(
            line.picking_id, line.move_id.scrap_id,
        ))
        _check_quarantine_sources(unmanaged.location_id)
        return super()._action_done()


class StockMove(models.Model):
    _inherit = "stock.move"

    def _gs25_check_quarantine_moves(self):
        unmanaged = self.sudo().filtered(lambda move: not _authorized_stock_operation(move.picking_id, move.scrap_id))
        _check_quarantine_sources(unmanaged.location_id)

    @api.model_create_multi
    def create(self, vals_list):
        locations = [vals.get("location_id", self.env.context.get("default_location_id")) for vals in vals_list
                     if vals.get("state", self.env.context.get("default_state")) == "done"]
        _check_quarantine_sources(self.env["stock.location"].browse([loc for loc in locations if loc]))
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("state") == "done":
            self._gs25_check_quarantine_moves()
        return super().write(vals)

    def _action_done(self, cancel_backorder=False):
        self.filtered(lambda move: move.state not in ("done", "cancel"))._gs25_check_quarantine_moves()
        return super()._action_done(cancel_backorder=cancel_backorder)


class StockScrap(models.Model):
    _inherit = "stock.scrap"

    def do_scrap(self):
        _check_quarantine_sources(self.sudo().filtered(
            lambda s: not _authorized_stock_operation(s.env["stock.picking"], s)
        ).location_id)
        return super().do_scrap()

class ReceivingExceptionPlan(models.Model):
    _inherit = "gs25.receiving.exception.plan"

    supply_key = fields.Char(readonly=True, copy=False)
    execution_state = fields.Selection(related="execution_picking_id.state", string="Trạng thái chứng từ kho")
    can_start_stock = fields.Boolean(compute="_compute_rc4_stock_actions")
    can_finish_stock = fields.Boolean(compute="_compute_rc4_stock_actions")
    can_act_on_plan = fields.Boolean(compute="_compute_rc4_plan_navigation")
    can_reinspect_rc4 = fields.Boolean(compute="_compute_rc4_plan_navigation")
    can_refresh_rc4 = fields.Boolean(compute="_compute_rc4_plan_navigation")
    can_verified_recount = fields.Boolean(compute="_compute_rc4_plan_navigation")
    execution_guidance = fields.Text(compute="_compute_execution_guidance", string="Điều kiện thực hiện")

    @api.depends("state", "origin", "method", "verification", "execution_state", "case_id.state", "can_act_on_plan",
                 "can_start_stock", "can_finish_stock", "line_id.posted_isolation_qty")
    @api.depends_context("uid")
    def _compute_execution_guidance(self):
        for plan in self:
            plan.execution_guidance = plan._gs25_execution_guidance()

    def _gs25_execution_guidance(self):
        if self.state in ("executed", "superseded") or self.case_id.state == "closed":
            return False
        if self.origin == "store" or self.state == "proposed":
            return "Cần phản hồi của kho tổng và phương án được quản lý NVT thống nhất trước khi thực hiện."
        if self.method == "reconcile":
            verification_notes = {
                "in_transit": ("Đối chiếu phiếu xuất DW, phiếu nhập NVT và phần thiếu đang ở trung chuyển. "
                               "Chưa có quy trình ghi nhận hoàn tất đối soát tồn trung chuyển khi chưa xác minh."),
                "unshipped": "Đối chiếu số lượng đặt và số lượng DW thực xuất.",
                "document_overstated": (
                    "Sau khi NVT ghi sổ phần thực nhận, nhân viên DW có quyền xuất kho thực hiện hiệu chỉnh "
                    "từ trung chuyển về vị trí xuất gốc, kèm biên bản xác minh hàng còn tại DW."
                ),
                "transport_loss": "Giữ nghĩa vụ mở cho đến khi có quy trình phê duyệt và ghi nhận mất hàng.",
                "count_error": "Quản lý có thể mở lần đếm lại có lưu lịch sử trước khi phiếu nhập được ghi sổ.",
            }
            basis = verification_notes.get(self.verification, "Cần bổ sung căn cứ về lượng đặt, thực xuất và thực nhận.")
            return basis
        if self.method == "hold":
            return "Tiếp tục chờ căn cứ xác minh. Khi có thông tin mới, quản lý NVT có thể yêu cầu xem xét lại trên hồ sơ nguồn."
        if not self.can_act_on_plan:
            return "Mở hồ sơ nguồn để kiểm tra trạng thái và phiên bản hiện hành trước khi thực hiện."
        if self.method == "makeup" and self.verification != "in_transit":
            return "Giao bù cần căn cứ DW đã xuất nhưng NVT chưa nhận."
        if self.method != "makeup" and (self.verification != "posted" or not self.line_id.posted_isolation_qty):
            return "Cần có chứng từ ghi nhận tồn cách ly đúng nguồn và lô trước khi thực hiện."
        if self.method in SUPPLY and self.state == "executing" and self.execution_state == "done":
            return "Hoàn tất tiếp nhận chuyến giao mới để quản lý NVT đối chiếu số lượng đã nhập tồn bán."
        if self.method == "recheck":
            return "Nhân viên NVT ghi kết quả kiểm tra lại, kèm lý do và bằng chứng."
        if self.method == "scrap":
            return "Tiêu hủy cần người duyệt và người thực hiện được cấu hình, quyền Tồn kho, tồn cách ly khả dụng, lý do và bằng chứng."
        if self.method == "release":
            return "Giải phóng cần thẩm quyền đã cấu hình, tồn cách ly khả dụng và kiểm tra lại đạt, xác minh nguồn gốc, quyền sở hữu và hạn sử dụng."
        if self.can_start_stock or self.can_finish_stock:
            return False
        if self.method in SUPPLY:
            return "Kho tổng thực hiện khi chính sách giao bù hoặc giao thay thế tương ứng đã được bật."
        return "Nhân viên NVT chuẩn bị phiếu trả. Quản lý NVT kiểm tra và xác nhận chứng từ kho."

    @api.depends("state", "origin", "method", "verification", "execution_state", "line_id.revision", "line_id.posted_isolation_qty",
                 "line_id.exception_id.state", "line_id.exception_id.revision", "line_id.exception_id.stale",
                 "case_id.picking_id.state", "case_id.picking_id.gs25_inventory_completed",
                 "case_id.verified_recount_pending", "case_id.line_ids.plan_ids.state")
    @api.depends_context("uid")
    def _compute_rc4_plan_navigation(self):
        manager = self.env.user.has_group(ROLE + "manager")
        for plan in self:
            case = plan.line_id.exception_id
            active = (case.state == "handling" and not case.stale and plan.origin == "dw"
                      and plan.line_id.revision == case.revision)
            plan.can_act_on_plan = active
            plan.can_reinspect_rc4 = (active and plan._gs25_can_prepare_as_store_user() and plan.method in ("release", "recheck")
                                      and plan.state in ("agreed", "executing") and plan.verification == "posted"
                                      and bool(plan.line_id.posted_isolation_qty))
            plan.can_refresh_rc4 = (active and manager and plan.method in SUPPLY and plan.state == "executing"
                                    and plan.execution_state == "done")
            plan.can_verified_recount = active and manager and plan._gs25_verified_recount_allowed()

    @api.depends("state", "method", "origin", "verification", "execution_state", "line_id.posted_isolation_qty",
                 "case_id.state", "case_id.picking_id.gs25_inventory_completed", "case_id.picking_id.state")
    @api.depends_context("uid")
    def _compute_rc4_stock_actions(self):
        for plan in self:
            if plan._gs25_is_transit_return():
                plan.can_start_stock = (
                    plan.state == "agreed" and plan.origin == "dw" and plan.case_id.state == "handling"
                    and plan.case_id.picking_id.gs25_inventory_completed and plan.case_id.picking_id.state == "done"
                    and plan._gs25_can_execute_transit_return()
                )
                plan.can_finish_stock = False
                continue
            eligible = (plan.method in (*PHYSICAL, *SUPPLY) and plan.origin == "dw"
                        and plan.line_id.exception_id.state == "handling"
                        and self.env.user.has_group(ROLE + plan._gs25_execution_role()))
            if eligible and plan.method != "makeup":
                eligible = plan.verification == "posted" and bool(plan.line_id.posted_isolation_qty)
            elif eligible:
                eligible = plan.verification == "in_transit"
            if eligible and plan.method in ("scrap", "release"):
                policy = plan.line_id.exception_id._gs25_rc4_policy()
                eligible = (self.env.uid in policy[plan.method + "_executor_ids"].ids
                            and self.env.user.has_group("stock.group_stock_user"))
            if eligible and plan.method in SUPPLY:
                policy = plan.line_id.exception_id._gs25_rc4_policy()
                eligible = bool(policy.allow_makeup if plan.method == "makeup" else policy.allow_replacement)
            plan.can_start_stock = (eligible and plan.state == "agreed" and (
                plan.method != "return" or plan._gs25_can_prepare_as_store_user()
            ))
            plan.can_finish_stock = eligible and plan.state == "executing" and plan.execution_state not in (
                False, "done", "cancel",
            ) and self.env.user.has_group(ROLE + plan._gs25_execution_role(finish=True))
    _unique_active_supply = models.Constraint(
        "UNIQUE(supply_key)", "Đã có chuyến thay thế đang mở cho cùng DX và sản phẩm.",
    )

    def _gs25_execution_role(self, finish=False):
        if self.method in SUPPLY or self._gs25_is_transit_return():
            return "warehouse"
        return "manager" if finish or self.method in ("scrap", "release") else "user"

    def _gs25_is_transit_return(self):
        return self.method == "reconcile" and self.verification == "document_overstated"

    def _gs25_can_execute_transit_return(self):
        user = self.env.user
        return (
            user.has_group(ROLE + "warehouse")
            and user.has_group("gs25_replenishment.group_gs25_replenishment_central")
            and user.has_group("stock.group_stock_user")
        )

    def _gs25_can_prepare_as_store_user(self):
        user = self.env.user
        return user.has_group(ROLE + "manager") or (
            user.has_group(ROLE + "user") and self.case_id.owner_id == user
        )

    def _gs25_lock_execution(self, version, states, role=None):
        self.ensure_one()
        self.check_access("read")
        case = self.line_id.exception_id
        role = role or self._gs25_execution_role()
        case._gs25_rc4_lock(role, version)
        self.invalidate_recordset()
        if role == "user" and not self._gs25_can_prepare_as_store_user():
            raise AccessError("Chỉ người phụ trách hồ sơ hoặc quản lý NVT được thực hiện bước chuẩn bị này.")
        case._gs25_require_state(("handling",))
        if self.state not in states or self.origin != "dw" or self.line_id.revision != case.revision:
            raise ValidationError("Phương án đã thay đổi hoặc chưa đủ điều kiện thực hiện.")
        self._gs25_rc4_check_capacity()
        return case

    def _gs25_verified_recount_allowed(self):
        return bool(self._gs25_verified_recount_plans())

    def _gs25_verified_recount_plans(self):
        self.ensure_one()
        case = self.case_id.sudo()
        receipt = case.picking_id
        if (self.method != "reconcile" or self.verification != "count_error" or self.state != "agreed"
                or case.kind != "sl" or case.verified_recount_pending or receipt.gs25_inventory_completed
                or receipt.state in ("done", "cancel")):
            return self.browse()
        if (receipt.gs25_exception_ids - case).filtered("forwarded_at"):
            return self.browse()
        lines = case._gs25_current_lines()
        plans = lines.plan_ids.filtered(lambda plan: plan.origin == "dw")
        active = plans.filtered(lambda plan: plan.state in ("proposed", "agreed", "executing"))
        if (self.sudo() not in active or any(plans.mapped("executed_qty"))
                or any(p.state != "agreed" or p.method != "reconcile" or p.verification != "count_error" for p in active)):
            return self.browse()
        for line in lines:
            quantity = sum(active.filtered(lambda p: p.line_id == line).mapped("quantity"))
            if line.uom_id.compare(quantity, line.quantity):
                return self.browse()
        return active.with_env(self.env)

    def _gs25_start_verified_recount(self, version, note, attachments):
        case = self._gs25_lock_execution(version, ("agreed",), role="manager")
        receipt = case.picking_id
        receipt._gs25_lock_receiving(manager=True)
        plans = self._gs25_verified_recount_plans()
        if not note or not attachments or not plans:
            raise ValidationError(
                "Cần biên bản xác nhận sai sót kiểm đếm, phiếu nhập chưa ghi sổ "
                "và phương án đếm lại đã được thống nhất cho toàn bộ dòng sai lệch hiện hành."
            )
        receipt._gs25_open_count_revision(note)
        other = receipt.gs25_exception_ids - case
        for quality_case in other.filtered(lambda item: item.state != "cancelled"):
            quality_case._gs25_update({"state": "supplement" if quality_case.first_submitted_at else "draft",
                                        "confirmed_by": False, "confirmed_at": False})
        plans._gs25_rc4_write({"state": "superseded"})
        case._gs25_rc4_event("recount_verified", note, plan=self, attachments=attachments, changes={
            "verified_recount_pending": True, "verified_recount_revision": 0,
            "response_version": case.response_version + 1,
        })
        case._gs25_notify("user", "GS25 - Cần kiểm đếm lại trước khi ghi nhận nhập kho")

    def _gs25_stock_policy(self, case):
        policy = case._gs25_rc4_policy()
        if policy:
            policy.flush_recordset()
            self.env.cr.execute("SELECT id FROM gs25_receiving_resolution_policy WHERE id = %s FOR SHARE", (policy.id,))
            policy.invalidate_recordset()
        if self.method in ("scrap", "release"):
            if (self.env.uid not in policy[self.method + "_executor_ids"].ids
                    or self.agreed_by.id not in policy[self.method + "_approver_ids"].ids
                    or not self.env.user.has_group("stock.group_stock_user")):
                raise AccessError("Chưa có thẩm quyền duyệt và thực hiện hiện hành cho phương án này.")
        return policy

    def _gs25_posted_source(self, case):
        line = self.line_id.sudo()
        if self.verification != "posted" or not line.posted_isolation_qty:
            raise ValidationError("Chưa có tồn cách ly đúng nguồn, lô và công ty để thực hiện.")
        receipt = case.picking_id._gs25_stock_environment()
        cfg = receipt._gs25_lock_layout(case.store_warehouse_id.sudo(), True)
        quarantine = line.isolation_picking_id
        qc = line.quality_line_id
        moves = quarantine.move_line_ids.filtered(lambda ml: ml.gs25_receiving_quality_id == qc)
        sources = moves.location_dest_id
        if (
            not qc or not moves
            or quarantine.state != "done" or not quarantine.gs25_inventory_receipt_id == receipt
            or len(sources) != 1 or sources not in (cfg.rejected_id | cfg.verification_id)
            or any(ml.lot_id != qc.lot_id or ml.product_id != line.product_id
                   or ml.owner_id or ml.result_package_id for ml in moves)
            or (line.product_id.tracking != "none" and (not line.lot_id or line.lot_id != qc.lot_id))
        ):
            raise ValidationError("Chưa có tồn cách ly đúng nguồn, lô và công ty để thực hiện.")
        other = line.plan_ids.filtered(lambda p: p != self and p.method in (*PHYSICAL, "replace") and p.origin == "dw")
        used = sum(p.quantity if p.state == "executing" else p.executed_qty for p in other)
        if line.uom_id.compare(self.quantity + used, line.posted_isolation_qty) > 0:
            raise ValidationError("Vượt lượng tồn cách ly của hồ sơ sau khi trừ phần đã hoặc đang xử lý.")
        return receipt, qc, sources

    def _gs25_validate_release(self, case, receipt, qc):
        latest = case.sudo().resolution_event_ids.filtered(
            lambda e: e.plan_id.id == self.id and e.operation == "reinspect"
        )[:1]
        if (
            not latest or latest.inspection_result != "pass" or not latest.ownership_verified
            or not latest.evidence_ids or latest.lot_id != qc.lot_id
            or self.uom_id.compare(latest.inspected_qty, self.quantity) < 0
        ):
            raise ValidationError("Cần kết quả kiểm tra lại đạt, đủ lượng, có bằng chứng nguồn và quyền sở hữu.")
        receipt._gs25_check_sales_lots(qc)

    def _gs25_reinspect(self, version, note, result, ownership, attachments):
        case = self._gs25_lock_execution(version, ("agreed", "executing"), role="user")
        if self.method not in ("release", "recheck") or result not in ("pass", "fail") or not note or not attachments:
            raise ValidationError("Cần lý do, kết quả và bằng chứng cho lần kiểm tra lại.")
        receipt, qc, _ = self._gs25_posted_source(case)
        if result == "pass":
            receipt._gs25_check_sales_lots(qc)
        case._gs25_rc4_event("reinspect", note, plan=self, attachments=attachments, extra={
            "inspected_qty": self.quantity, "lot_id": qc.lot_id.id, "expiration_snapshot": qc.lot_id.expiration_date,
            "original_quality_id": qc.id, "inspection_result": result, "ownership_verified": ownership,
        })

    def _gs25_rc4_new_picking(self, receipt, picking_type, source, destination, direction, origin_moves=None):
        picking = receipt.create({
            "picking_type_id": picking_type.id, "company_id": receipt.company_id.id,
            "location_id": source.id, "location_dest_id": destination.id,
            "origin": self.line_id.exception_id.display_name, "gs25_proposal_id": receipt.gs25_proposal_id.id,
        })
        picking._gs25_write_receipt({"gs25_resolution_plan_id": self.id, "gs25_resolution_kind": direction})
        count = self.line_id.sudo().count_line_id
        picking.env["stock.move"].create({
            "picking_id": picking.id, "company_id": receipt.company_id.id, "product_id": self.line_id.product_id.id,
            "product_uom": self.uom_id.id, "product_uom_qty": self.quantity,
            "location_id": source.id, "location_dest_id": destination.id,
            "move_orig_ids": [Command.set(origin_moves.ids)] if origin_moves else [],
            "gs25_proposal_id": receipt.gs25_proposal_id.id,
            "gs25_proposal_line_id": count.receipt_move_id.gs25_proposal_line_id.id,
        })
        return picking

    def _gs25_rc4_no_push(self, receipt, warehouse, destination):
        if receipt.env["stock.rule"]._get_push_rule(self.line_id.product_id, destination, {
            "warehouse_id": warehouse, "route_ids": self.line_id.product_id.route_ids,
        }):
            raise ValidationError("Vị trí đích có quy tắc đẩy hàng. Cần xác minh tuyến trước khi điều chuyển.")

    def _gs25_rc4_target(self, case, receipt, policy):
        if self.method == "release":
            return case.store_warehouse_id.sudo().lot_stock_id
        destination = policy.dw_return_location_id
        dw = case.central_warehouse_id.sudo()
        if not destination:
            raise ValidationError("Cần cấu hình vị trí giữ hàng trả tại DW ngoài cây tồn bán.")
        ids = tuple({int(node) for node in (destination.parent_path or "").split("/") if node})
        if ids:
            self.env.cr.execute("SELECT id FROM stock_location WHERE id IN %s ORDER BY id FOR SHARE", (ids,))
        destination.invalidate_recordset()
        path = {int(node) for node in (destination.parent_path or "").split("/") if node}
        if (not destination.active or destination.usage != "internal" or destination.company_id != case.company_id
                or dw.view_location_id.id not in path or dw.lot_stock_id.id in path):
            raise ValidationError("Vị trí nhận trả không hợp lệ hoặc thuộc cây tồn bán DW.")
        return destination

    def _gs25_rc4_supply(self, case, policy, attachments):
        if self.method == "replace":
            if not policy.allow_replacement:
                raise ValidationError("Chưa có chính sách giao thay thế đã được cấu hình.")
            receipt, _, _ = self._gs25_posted_source(case)
            direction = "replace"
        else:
            if (not policy.allow_makeup or self.verification != "in_transit"
                    or not self.line_id.source_move_line_id or not case.picking_id.gs25_inventory_completed
                    or not attachments):
                raise ValidationError("Giao bổ sung thủ công cần cấu hình, phiếu nhận đã ghi sổ và biên bản xác minh.")
            receipt = case.picking_id._gs25_stock_environment()
            direction = "makeup"
        # Any open dispatch or receipt for the SKU can already carry this DX's supply.
        proposal = receipt.gs25_proposal_id
        product = self.line_id.product_id
        if receipt.env["stock.move"].search_count([
            ("gs25_proposal_id", "=", proposal.id), ("product_id", "=", product.id),
            ("picking_type_id.code", "in", ("incoming", "outgoing")), ("state", "not in", ("done", "cancel")),
        ], limit=1):
            raise ValidationError("DX còn chuyến hoặc Backorder đang mở cho sản phẩm này.")
        dw, nvt = case.central_warehouse_id.sudo(), case.store_warehouse_id.sudo()
        if not dw.out_type_id.active or not nvt.in_type_id.active or receipt.location_id.usage != "transit":
            raise ValidationError("Tuyến DW – NVT không còn khả dụng.")
        self._gs25_rc4_write({"supply_key": "%s:%s" % (proposal.id, product.id)})
        dispatch = self._gs25_rc4_new_picking(
            receipt, dw.out_type_id, dw.lot_stock_id, receipt.location_id, direction + "_out",
        )
        incoming = self._gs25_rc4_new_picking(
            receipt, nvt.in_type_id, receipt.location_id, nvt.wh_input_stock_loc_id, direction + "_in", dispatch.move_ids,
        )
        incoming.action_confirm()
        if not incoming._gs25_store_moves(nvt):
            incoming.move_ids._push_apply()
        store = incoming._gs25_store_moves(nvt)
        if len(store) != 1 or store.move_orig_ids != incoming.move_ids:
            raise ValidationError("Quy tắc kho chuẩn chưa tạo NVT/STOR cho chuyến ngoại lệ.")
        # Odoo can create a waiting push move with zero demand before any quantity is picked.
        # Forecast only the planned STOR. RC-3 later replaces that demand with the QC-passed amount.
        quantity = self.uom_id._compute_quantity(self.quantity, store.product_id.uom_id, round=False)
        store.product_uom_qty = receipt._gs25_move_quantity(store, quantity)
        return dispatch, incoming

    def _gs25_return_overstated_dispatch(self, case, attachments):
        if not self._gs25_can_execute_transit_return():
            raise AccessError("Chỉ nhân viên DW có quyền thao tác chứng từ kho được hiệu chỉnh xuất ghi thừa.")
        if not attachments:
            raise ValidationError("Cần biên bản xác minh hàng vẫn còn tại DW.")
        line = self.line_id
        receipt = case.picking_id
        count = line.count_line_id
        source = line.source_move_line_id
        dw = case.central_warehouse_id
        transit = receipt.location_id
        product = line.product_id
        lot = line.lot_id
        unit = product.uom_id
        if (receipt.state != "done" or not receipt.gs25_inventory_completed
                or line.kind != "shortage" or not source or transit.usage != "transit"):
            raise ValidationError("Cần hoàn tất ghi sổ phần thực nhận và xác định dòng xuất gốc tại trung chuyển.")
        source.check_access("read")
        origin = source.move_id
        _lock_stock_records(origin)
        source.invalidate_recordset()
        dispatch = source.picking_id
        destination = source.location_id
        return_type = dispatch.picking_type_id.return_picking_type_id
        if (dispatch not in case.dispatch_ids or dispatch.company_id != case.company_id
                or dispatch.picking_type_id != dw.out_type_id or dispatch.state != "done"
                or origin.state != "done" or source.state != "done" or dispatch.gs25_proposal_id != case.proposal_id
                or source.location_dest_id != transit or destination != dw.lot_stock_id
                or source.product_id != product or source.lot_id != lot or not product.is_storable
                or (product.tracking != "none" and not lot)
                or source.owner_id or source.package_id or source.result_package_id
                or not return_type.active or return_type.code != "incoming" or return_type.warehouse_id != dw
                or return_type.default_location_dest_id != destination):
            raise ValidationError("Dòng xuất gốc, lô hoặc tuyến hiệu chỉnh trung chuyển về DW chưa đủ căn cứ.")
        downstream = origin.move_dest_ids.filtered(lambda move: move.state != "cancel")
        if (downstream != count.receipt_move_id
                or origin.move_line_ids.filtered(lambda row: row.lot_id == lot) != source):
            raise ValidationError("Dòng xuất cùng lô có nhiều phân bổ. Cần đối chiếu nguồn trước khi hiệu chỉnh.")
        corrections = origin.returned_move_ids.filtered(lambda move: move.state != "cancel")
        if any(move.state != "done" for move in corrections):
            raise ValidationError("Đã có chứng từ hiệu chỉnh dòng xuất đang xử lý.")
        returned = sum(corrections.move_line_ids.filtered(
            lambda row: row.location_id == transit and row.lot_id == lot
        ).mapped("quantity_product_uom"))
        quantity = self.uom_id._compute_quantity(self.quantity, unit, round=False)
        missing = count.uom_id._compute_quantity(count.shipped_qty - count.counted_qty, unit, round=False)
        if (unit.compare(quantity, 0) <= 0 or unit.compare(returned + quantity, missing) > 0
                or (product.tracking == "serial" and unit.compare(quantity, 1) != 0)):
            raise ValidationError("Lượng hiệu chỉnh vượt phần xuất ghi thừa còn lại hoặc sai đơn vị của số sê-ri.")

        dw._gs25_lock_stock_rows(lot)
        # L??ng trung chuy?n ch? ???c ??c trong ph?m vi d?ng xu?t g?c ?? x?c minh.
        quants = self.env["stock.quant"].sudo().search([
            ("company_id", "=", case.company_id.id), ("location_id", "=", transit.id),
            ("product_id", "=", product.id), ("lot_id", "=", lot.id or False),
            ("owner_id", "=", False), ("package_id", "=", False),
        ])
        dw._gs25_lock_stock_rows(quants, exclusive=True)
        if unit.compare(sum(quant.quantity - quant.reserved_quantity for quant in quants), quantity) < 0:
            raise ValidationError("Tồn khả dụng của lô tại trung chuyển không đủ để hiệu chỉnh.")
        self._gs25_rc4_no_push(receipt, dw, destination)
        with native_inventory_operation():
            picking = self.env["stock.picking"].create({
                "company_id": case.company_id.id, "picking_type_id": return_type.id,
                "location_id": transit.id, "location_dest_id": destination.id,
                "return_id": dispatch.id, "origin": case.display_name,
                "move_ids": [Command.create({
                    "product_id": product.id, "product_uom": unit.id, "product_uom_qty": quantity,
                    "location_id": transit.id, "location_dest_id": destination.id,
                    "origin_returned_move_id": origin.id,
                })],
            })
            picking.action_confirm()
            move = picking.move_ids
            move._do_unreserve()
            allocation = [(transit.id, lot.id or False, quantity)]
            dw._gs25_reserve_qualified_move(move, allocation)
            dw._gs25_check_qualified_move_plan(move, allocation)
            move.picked = True
            picking.with_context(skip_backorder=True, skip_sms=True).button_validate()
            if picking.state != "done" or move.state != "done":
                raise ValidationError("Odoo chưa hoàn tất chứng từ hiệu chỉnh xuất ghi thừa.")
            dw._gs25_check_qualified_move_plan(move, allocation)
            return picking

    def _gs25_rc4_start(self, version, note, attachments=None):
        case = self._gs25_lock_execution(version, ("agreed",))
        if not note:
            raise ValidationError("Cần ghi căn cứ bắt đầu thực hiện.")
        if self.execution_picking_id or self.execution_scrap_id or self.replacement_receipt_id:
            raise ValidationError("Phương án đã gắn chứng từ.")
        now = fields.Datetime.now()
        opening = {"execution_started_at": case.execution_started_at or now}
        if self._gs25_is_transit_return():
            picking = self._gs25_return_overstated_dispatch(case, attachments)
            self._gs25_rc4_write({"execution_picking_id": picking.id, "started_at": now, "state": "executing"})
            case._gs25_rc4_event("start", note, plan=self, attachments=attachments, changes=opening)
            self._gs25_rc4_record_progress(self.quantity, note)
            return
        if self.method in ("reconcile", "hold", "recheck"):
            raise ValidationError("Nghĩa vụ còn chờ căn cứ đối soát hoặc chính sách thực thi đã được phê duyệt.")
        policy = self._gs25_stock_policy(case)
        if self.method in SUPPLY:
            picking, incoming = self._gs25_rc4_supply(case, policy, attachments)
            self._gs25_rc4_write({"execution_picking_id": picking.id, "replacement_receipt_id": incoming.id,
                                  "state": "executing", "started_at": now})
        else:
            receipt, qc, source = self._gs25_posted_source(case)
            receipt._gs25_check_available_stock({0: [(qc, self.quantity)]}, source, reservations=True)
            if self.method == "scrap":
                if not attachments:
                    raise ValidationError("Tiêu hủy cần bằng chứng và lý do thực hiện.")
                scrap = receipt.env["stock.scrap"].create({
                    "company_id": case.company_id.id, "product_id": qc.product_id.id,
                    "product_uom_id": self.uom_id.id, "lot_id": qc.lot_id.id,
                    "location_id": source.id, "scrap_qty": self.quantity, "origin": case.display_name,
                })
                token = _authorized_scrap.set(scrap.id)
                try:
                    scrap.action_validate()
                finally:
                    _authorized_scrap.reset(token)
                if scrap.state != "done":
                    raise ValidationError("Odoo chưa xác nhận xong chứng từ tiêu hủy.")
                self._gs25_rc4_write({"execution_scrap_id": scrap.id, "started_at": now, "state": "executing"})
                case._gs25_rc4_event("start", note, plan=self, attachments=attachments, changes=opening)
                self._gs25_rc4_record_progress(scrap.scrap_qty, note)
                return
            target = self._gs25_rc4_target(case, receipt, policy)
            if self.method == "release":
                self._gs25_validate_release(case, receipt, qc)
            self._gs25_rc4_no_push(receipt, case.store_warehouse_id.sudo(), target)
            internal_type = case.store_warehouse_id.sudo().int_type_id
            if not internal_type.active or internal_type.code != "internal":
                raise ValidationError("Loại điều chuyển nội bộ NVT không còn phù hợp.")
            picking = self._gs25_rc4_new_picking(receipt, internal_type, source, target, self.method)
            self._gs25_rc4_write({"execution_picking_id": picking.id, "state": "executing", "started_at": now})
        case._gs25_rc4_event("start", note, plan=self, attachments=attachments, changes=opening)

    def _gs25_rc4_record_progress(self, quantity, note, terminal=True):
        self.ensure_one()
        case = self.line_id.exception_id
        if self.uom_id.compare(quantity, self.executed_qty) < 0 or self.uom_id.compare(quantity, self.quantity) > 0:
            raise ValidationError("Lượng xác nhận từ chứng từ không phù hợp phương án.")
        complete = self.uom_id.compare(quantity, self.quantity) == 0
        vals = {"executed_qty": quantity}
        if terminal:
            vals.update(state="executed" if complete else "superseded", executed_at=fields.Datetime.now(), supply_key=False)
        self._gs25_rc4_write(vals)
        case._gs25_rc4_event("progress", note, plan=self)
        if terminal:
            case._gs25_notify("manager", "GS25 - Đã cập nhật thực hiện phương án")
            if case._gs25_rc4_complete():
                case._gs25_notify("manager", "GS25 - Hồ sơ đủ điều kiện đóng")

    def _gs25_cancel_unposted_resolution(self):
        if not self:
            return
        plans = self.sudo()
        related = plans.execution_picking_id | plans.replacement_receipt_id
        _lock_stock_records(related)
        if (any(p.state == "done" for p in related)
                or any(plan.executed_qty or plan.execution_scrap_id for plan in plans)):
            raise ValidationError("Đã có lượng ghi nhận trên chứng từ. Cần đối chiếu tiến độ trước khi điều chỉnh.")
        with _native_execution(related):
            related.filtered(lambda p: p.state != "cancel").action_cancel()
        self._gs25_rc4_write({"state": "superseded", "supply_key": False})

    def _gs25_rc4_finish(self, version, note):
        case = self._gs25_lock_execution(version, ("executing",), role=self._gs25_execution_role(finish=True))
        if not note:
            raise ValidationError("Cần ghi nội dung xác nhận chứng từ.")
        policy = self._gs25_stock_policy(case)
        plan = self.sudo()
        picking = plan.execution_picking_id._gs25_stock_environment()
        _lock_stock_records(picking)
        if picking.gs25_resolution_plan_id != plan or picking.state in ("done", "cancel") or len(picking.move_ids) != 1:
            raise ValidationError("Chứng từ thực hiện không còn phù hợp.")
        move = picking.move_ids
        _lock_stock_records(move)
        if (
            move.product_id != self.line_id.product_id or move.product_uom != self.uom_id
            or self.uom_id.compare(move.product_uom_qty, self.quantity) or picking.gs25_proposal_id != case.sudo().proposal_id
            or move.location_id != picking.location_id or move.location_dest_id != picking.location_dest_id
        ):
            raise ValidationError("Dòng kho đã đổi sản phẩm, đơn vị, số lượng hoặc chứng từ nguồn.")
        if self.method in SUPPLY:
            origin = case.picking_id.sudo()
            incoming = plan.replacement_receipt_id
            dw, nvt = case.central_warehouse_id.sudo(), case.store_warehouse_id.sudo()
            _lock_stock_records(incoming)
            _lock_stock_records(incoming.move_ids)
            if (picking.picking_type_id != dw.out_type_id or picking.location_id != dw.lot_stock_id
                    or picking.location_dest_id != origin.location_id or incoming.gs25_resolution_plan_id != plan
                    or incoming.picking_type_id != nvt.in_type_id or incoming.location_id != origin.location_id
                    or incoming.location_dest_id != nvt.wh_input_stock_loc_id or incoming.state in ("done", "cancel")
                    or len(incoming.move_ids) != 1 or incoming.move_ids.move_orig_ids != move
                    or incoming.move_ids.product_id != move.product_id
                    or self.uom_id.compare(incoming.move_ids.product_uom_qty, self.quantity)):
                raise ValidationError("Chuỗi giao bổ sung hoặc thay thế đã thay đổi.")
            if not (policy.allow_makeup if self.method == "makeup" else policy.allow_replacement):
                raise ValidationError("Chính sách cung ứng ngoại lệ không còn hiệu lực.")
            picking.action_confirm()
            receipt = case.picking_id._gs25_stock_environment()
            receipt._gs25_clear_reservations(move)
            product = move.product_id
            stock = dw._gs25_qualified_stock(product, supply=True, lock=True)
            available = dw._gs25_qualified_allocations(product, stock)[product.id]
            allocation, assigned = dw._gs25_take_qualified_stock(product, available, move.product_qty)
            if product.uom_id.compare(assigned, move.product_qty):
                raise ValidationError("DW không đủ hàng đủ điều kiện cho chuyến ngoại lệ.")
            dw._gs25_reserve_qualified_move(move, allocation)
            dw._gs25_check_qualified_move_plan(move, allocation)
            move.picked = True
            picking._gs25_native_done()
            case._gs25_rc4_event("progress", note, plan=self)
            case._gs25_notify("user", "GS25 - DW đã xuất hàng cho phương án ngoại lệ")
            return
        receipt, qc, source = self._gs25_posted_source(case)
        target = self._gs25_rc4_target(case, receipt, policy)
        if (picking.location_id != source or picking.location_dest_id != target
                or picking.picking_type_id != case.store_warehouse_id.sudo().int_type_id
                or not picking.picking_type_id.active):
            raise ValidationError("Vị trí của chứng từ thực hiện đã thay đổi.")
        if self.method == "release":
            self._gs25_validate_release(case, receipt, qc)
        self._gs25_rc4_no_push(receipt, case.store_warehouse_id.sudo(), target)
        picking.action_confirm()
        receipt._gs25_clear_reservations(move)
        entries = {move.id: [(qc, self.quantity)]}
        receipt._gs25_check_available_stock(entries, source, reservations=True)
        receipt._gs25_stock_lines(entries, picked=True)
        picking._gs25_native_done()
        actual = sum(move.move_line_ids.mapped("quantity_product_uom"))
        done = qc.product_id.uom_id._compute_quantity(actual, self.uom_id, round=False)
        self._gs25_rc4_record_progress(done, note)

    def _gs25_rc4_refresh(self, version, note):
        case = self._gs25_lock_execution(version, ("executing",), role="manager")
        if self.method not in SUPPLY:
            raise ValidationError("Chỉ cập nhật nhận hàng cho phương án bổ sung hoặc thay thế.")
        receipt = self.sudo().replacement_receipt_id
        _lock_stock_records(receipt)
        if (not receipt.gs25_inventory_completed or receipt.gs25_receiving_state != "completed"
                or receipt.gs25_resolution_plan_id.id != self.id or self.sudo().execution_picking_id.state != "done"):
            raise ValidationError("Hàng thay thế chưa hoàn tất tiếp nhận và lưu kho hợp lệ.")
        qty = sum(receipt._gs25_current_quality().mapped("gs25_sale_qty"))
        self._gs25_rc4_record_progress(self.line_id.product_id.uom_id._compute_quantity(qty, self.uom_id, round=False),
                                       note or "Đối chiếu lượng đã nhập tồn bán của chuyến thay thế.")

    def _gs25_rc4_open_plan(self, operation, permission_field):
        self.ensure_one()
        self.check_access("read")
        if not self.can_act_on_plan or not self[permission_field]:
            raise AccessError("Thao tác không phù hợp trạng thái hoặc vai trò.")
        return self.line_id.exception_id._gs25_rc4_open(operation, plan=self)

    def action_rc4_start(self):
        return self._gs25_rc4_open_plan("start", "can_start_stock")

    def action_rc4_finish(self):
        return self._gs25_rc4_open_plan("finish", "can_finish_stock")

    def action_rc4_refresh(self):
        return self._gs25_rc4_open_plan("refresh", "can_refresh_rc4")

    def action_rc4_verified_recount(self):
        return self._gs25_rc4_open_plan("recount_verified", "can_verified_recount")

    def action_rc4_reinspect(self):
        return self._gs25_rc4_open_plan("reinspect", "can_reinspect_rc4")
