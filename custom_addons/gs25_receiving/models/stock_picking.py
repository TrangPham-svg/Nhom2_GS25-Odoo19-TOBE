from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools.float_utils import float_compare


class StockPicking(models.Model):
    _inherit = "stock.picking"

    gs25_receipt_scope = fields.Boolean(compute="_compute_gs25_receipt_scope", store=True, index=True)
    gs25_dispatch_ids = fields.Many2many(
        "stock.picking", "gs25_receipt_dispatch_rel", "receipt_id", "dispatch_id",
        compute="_compute_gs25_receipt_scope", store=True,
        string="Chứng từ xuất kho tổng",
    )
    gs25_related_receipt_ids = fields.Many2many(
        "stock.picking", "gs25_receipt_dispatch_rel", "dispatch_id", "receipt_id",
        string="Chứng từ tiếp nhận liên quan", readonly=True, copy=False,
    )
    gs25_notified_dispatch_ids = fields.Many2many(
        "stock.picking", "gs25_receipt_notified_rel", "receipt_id", "dispatch_id", copy=False,
    )
    gs25_receipt_dx = fields.Char(related="gs25_proposal_id.name", compute_sudo=True, string="Mã DX")
    gs25_receipt_warehouse_id = fields.Many2one(
        related="picking_type_id.warehouse_id", string="Kho nhận",
    )
    gs25_dispatch_warehouse_id = fields.Many2one(
        "stock.warehouse", compute="_compute_gs25_dispatch_details", string="Kho xuất",
    )
    gs25_dispatch_date = fields.Datetime(
        compute="_compute_gs25_dispatch_details", string="Thời điểm xuất gần nhất",
    )
    gs25_dispatch_ready = fields.Boolean(compute="_compute_gs25_dispatch_details")
    gs25_received_by = fields.Many2one("res.users", string="Người tiếp nhận", readonly=True, copy=False)
    gs25_received_at = fields.Datetime(string="Thời điểm tiếp nhận", readonly=True, copy=False)
    gs25_handover = fields.Char(string="Thông tin bàn giao", readonly=True, copy=False)
    gs25_receiving_note = fields.Text(string="Ghi chú tiếp nhận", readonly=True, copy=False)
    gs25_receipt_attachment_ids = fields.Many2many(
        "ir.attachment", "gs25_receipt_attachment_rel", "receipt_id", "attachment_id",
        string="Bằng chứng bàn giao", readonly=True, copy=False,
    )
    gs25_receiving_state = fields.Selection([
        ("waiting", "Chờ tiếp nhận"), ("counting", "Đang kiểm đếm"),
        ("quality", "Đang kiểm tra chất lượng"), ("ready", "Chờ hoàn tất nhập kho"),
        ("stock_pending", "Đã ghi nhận nhập, chờ lưu kho"),
        ("completed", "Hoàn tất nhập kho"),
    ], compute="_compute_gs25_receiving_state", string="Tiến độ tiếp nhận", store=True)
    gs25_count_state = fields.Selection(
        [("open", "Chưa chốt"), ("confirmed", "Đã xác nhận")],
        default="open", copy=False, readonly=True, string="Kiểm đếm",
    )
    gs25_quality_state = fields.Selection(
        [("open", "Chưa chốt"), ("recheck", "Cần kiểm tra lại"), ("confirmed", "Đã xác nhận")],
        default="open", copy=False, readonly=True, string="Chất lượng",
    )
    gs25_count_revision = fields.Integer(default=0, copy=False, readonly=True, string="Lần kiểm đếm")
    gs25_quality_revision = fields.Integer(default=0, copy=False, readonly=True, string="Lần kiểm tra chất lượng")
    gs25_inventory_completed = fields.Boolean(copy=False, readonly=True)
    gs25_count_line_ids = fields.One2many("gs25.receiving.count.line", "picking_id", readonly=True, copy=False)
    gs25_quality_line_ids = fields.One2many("gs25.receiving.quality.line", "picking_id", readonly=True, copy=False)

    @api.depends(
        "gs25_proposal_id.state", "gs25_proposal_id.name",
        "company_id.gs25_store_warehouse_id", "company_id.gs25_central_warehouse_id",
        "company_id.gs25_store_warehouse_id.code", "company_id.gs25_central_warehouse_id.code",
        "picking_type_id", "location_id.usage", "location_dest_id", "move_ids.move_orig_ids.picking_id",
        "move_ids.move_orig_ids.picking_id.gs25_proposal_id",
        "move_ids.move_orig_ids.picking_id.picking_type_id",
        "move_ids.move_orig_ids.picking_id.company_id",
        "move_ids.move_orig_ids.picking_id.location_dest_id",
    )
    def _compute_gs25_receipt_scope(self):
        for picking in self:
            sources = picking._gs25_receiving_sources()
            picking.gs25_dispatch_ids = sources
            picking.gs25_receipt_scope = bool(sources)

    def _gs25_receiving_sources(self):
        self.ensure_one()
        company = self.company_id
        if not company or self.gs25_proposal_id.state != "ordered" or not self.gs25_proposal_id.name:
            return self.env["stock.picking"]
        store = company._gs25_get_store_warehouse()
        central = company._gs25_get_central_warehouse()
        if (
            not store or not central
            or self.picking_type_id != store.in_type_id
            or self.location_id.usage != "transit"
            or self.location_dest_id != store.wh_input_stock_loc_id
        ):
            return self.env["stock.picking"]
        sources = self.move_ids.move_orig_ids.picking_id
        return sources.filtered(lambda source: (
            source.company_id == company and source.picking_type_id == central.out_type_id
            and source.location_dest_id == self.location_id
            and source.gs25_proposal_id == self.gs25_proposal_id
        ))

    @api.depends("gs25_dispatch_ids.date_done", "gs25_dispatch_ids.picking_type_id.warehouse_id",
                 "gs25_dispatch_ids.state")
    def _compute_gs25_dispatch_details(self):
        for picking in self:
            picking.gs25_dispatch_warehouse_id = picking.gs25_dispatch_ids.picking_type_id.warehouse_id[:1]
            picking.gs25_dispatch_date = max(filter(None, picking.gs25_dispatch_ids.mapped("date_done")), default=False)
            states = set(picking.gs25_dispatch_ids.mapped("state"))
            picking.gs25_dispatch_ready = "done" in states and states <= {"done", "cancel"}

    @api.depends(
        "gs25_receipt_scope", "gs25_received_at", "gs25_count_state",
        "gs25_quality_state", "state", "gs25_inventory_completed",
        "gs25_inventory_transfer_ids.state", "gs25_inventory_transfer_ids.gs25_inventory_destination",
    )
    def _compute_gs25_receiving_state(self):
        for picking in self:
            if not picking.gs25_receipt_scope or (
                picking.state in ("done", "cancel") and not picking.gs25_inventory_completed
            ):
                stage = False
            elif picking.state == "done" and picking.gs25_inventory_completed:
                awaiting_sale = picking.gs25_inventory_transfer_ids.filtered(
                    lambda transfer: transfer.gs25_inventory_destination == "store" and transfer.state != "done"
                )
                stage = "stock_pending" if awaiting_sale else "completed"
            elif not picking.gs25_received_at:
                stage = "waiting"
            elif picking.gs25_count_state != "confirmed":
                stage = "counting"
            elif picking.gs25_quality_state != "confirmed":
                stage = "quality"
            else:
                stage = "ready"
            picking.gs25_receiving_state = stage

    @api.model
    def _gs25_receiving_protected_fields(self):
        return {
            "gs25_receipt_scope", "gs25_dispatch_ids", "gs25_related_receipt_ids",
            "gs25_receiving_state",
            "gs25_notified_dispatch_ids", "gs25_received_by", "gs25_received_at", "gs25_handover",
            "gs25_receiving_note", "gs25_receipt_attachment_ids", "gs25_count_state",
            "gs25_quality_state", "gs25_count_revision", "gs25_quality_revision",
            "gs25_count_line_ids", "gs25_quality_line_ids", "gs25_inventory_completed",
        }

    @api.model_create_multi
    def create(self, vals_list):
        # Xóa giá trị mặc định đến từ context RPC trước khi tạo chứng từ.
        protected = self._gs25_receiving_protected_fields()
        if any(protected & vals.keys() for vals in vals_list):
            raise AccessError("Thông tin tiếp nhận chỉ được ghi bằng thao tác nghiệp vụ.")
        safe_context = {key: value for key, value in self.env.context.items()
                        if not (key.startswith("default_") and key[8:] in protected)}
        return super(StockPicking, self.with_context(safe_context)).create(vals_list)

    def write(self, vals):
        if self._gs25_receiving_protected_fields() & vals.keys():
            raise AccessError("Thông tin tiếp nhận chỉ được ghi bằng thao tác nghiệp vụ.")
        scope_fields = {"company_id", "gs25_proposal_id", "picking_type_id", "location_id", "location_dest_id"}
        if scope_fields & vals.keys() and self.sudo().filtered(
            lambda picking: picking.gs25_received_at and picking.state not in ("done", "cancel")
        ):
            raise ValidationError("Không thay đổi tuyến hoặc liên kết DX sau khi đã bắt đầu tiếp nhận.")
        return super().write(vals)

    def _gs25_write_receipt(self, vals):
        # Chỉ các action đã kiểm tra quyền mới gọi ghi metadata; không cấp quyền ghi Inventory.
        return super(StockPicking, self.sudo()).write(vals)

    def _gs25_check_receiving(self, manager=False, allow_posted=False):
        group = "group_receiving_manager" if manager else "group_receiving_user"
        if (self.env.user._gs25_inventory_role() == "dw"
                or not self.env.user.has_group("gs25_receiving." + group)):
            raise AccessError("Bạn không có quyền thực hiện thao tác tiếp nhận này.")
        self.check_access("read")
        for picking in self:
            if picking.company_id not in self.env.companies or not picking.sudo()._gs25_receiving_sources():
                raise AccessError("Phiếu không thuộc tuyến tiếp nhận DW – NVT được phép.")
            if picking.state == "cancel" or (
                picking.state == "done" and not (allow_posted and picking.gs25_inventory_completed)
            ):
                raise ValidationError("Chứng từ kho đã hoàn tất hoặc đã hủy.")

    def _gs25_lock_receiving(self, manager=False, allow_posted=False):
        self._gs25_check_receiving(manager=manager, allow_posted=allow_posted)
        if self:
            self.flush_recordset()
            self.env.cr.execute(
                "SELECT id FROM stock_picking WHERE id IN %s ORDER BY id FOR UPDATE",
                (tuple(self.ids),),
            )
            self.invalidate_recordset()
            self._gs25_check_receiving(manager=manager, allow_posted=allow_posted)

    def _gs25_receiving_wizard(self, operation):
        self.ensure_one()
        self._gs25_check_receiving(manager=operation != "start")
        context = {"default_picking_id": self.id, "default_operation": operation}
        if operation == "start":
            dispatches = self.gs25_dispatch_ids.filtered_domain([("state", "=", "done")])
            if dispatches:
                context["default_handover"] = "Tiếp nhận hàng theo phiếu xuất kho tổng %s." % ", ".join(
                    dispatches.mapped("name")
                )
        return {
            "type": "ir.actions.act_window", "name": "Tiếp nhận và kiểm tra hàng",
            "res_model": "gs25.receiving.operation", "view_mode": "form", "target": "new",
            "context": context,
        }

    def action_gs25_start_receiving(self):
        return self._gs25_receiving_wizard("start")

    def action_gs25_request_recount(self):
        return self._gs25_receiving_wizard("recount")

    def action_gs25_request_qc_recheck(self):
        return self._gs25_receiving_wizard("quality")

    def _gs25_start_receiving(self, handover, note, attachments):
        self.ensure_one()
        self._gs25_lock_receiving()
        if self.gs25_received_at:
            raise ValidationError("Phiếu đã bắt đầu tiếp nhận.")
        sources = self.sudo()._gs25_receiving_sources()
        if any(source.state not in ("done", "cancel") for source in sources):
            raise ValidationError("Chờ kho tổng hoàn tất xuất hàng của chuyến này.")
        self._gs25_snapshot_dispatch()
        self._gs25_write_receipt({
            "gs25_received_by": self.env.uid, "gs25_received_at": fields.Datetime.now(),
            "gs25_handover": handover, "gs25_receiving_note": note,
            "gs25_receipt_attachment_ids": [Command.set(attachments.ids)],
            "gs25_count_revision": 1, "gs25_quality_revision": 1,
        })
        self._gs25_receiving_log("Đã bắt đầu tiếp nhận hàng.")

    def _gs25_snapshot_dispatch(self):
        self.ensure_one()
        picking = self.sudo()
        sources = picking._gs25_receiving_sources()
        destinations = picking.move_ids.filtered(lambda move: move.state != "cancel")
        origins = destinations.move_orig_ids.filtered(lambda move: move.picking_id in sources and move.state == "done")
        if not origins:
            raise ValidationError("Chuyến giao chưa có dòng xuất đã hoàn tất.")
        Count = self.env["gs25.receiving.count.line"].sudo()
        allocated = self.env["gs25.receiving.dispatch.allocation"]._gs25_lock_allocations(origins.move_line_ids)
        values = []
        for move in destinations.sorted("id"):
            uom = move.product_id.uom_id
            remaining = move.product_uom._compute_quantity(move.product_uom_qty, uom, round=False)
            source_moves = move.move_orig_ids & origins
            if not source_moves and not any(source.state == "cancel" for source in move.move_orig_ids):
                raise ValidationError("Có dòng nhập chưa xác định được chuyến xuất tương ứng.")
            for source_line in source_moves.move_line_ids.sorted("id"):
                if source_line.product_id != move.product_id:
                    raise ValidationError("Dòng xuất và dòng nhập không cùng sản phẩm.")
                available = source_line.quantity_product_uom - allocated.get(source_line.id, 0)
                quantity = min(remaining, available)
                if float_compare(quantity, 0, precision_rounding=uom.rounding) <= 0:
                    continue
                values.append({
                    "picking_id": self.id, "revision": 1, "receipt_move_id": move.id,
                    "source_move_line_id": source_line.id, "expected_product_id": move.product_id.id,
                    "actual_product_id": move.product_id.id, "shipped_qty": quantity,
                    "ordered_qty": move.gs25_proposal_line_id.approved_qty
                    if move.gs25_proposal_line_id else source_line.move_id.gs25_proposal_line_id.approved_qty,
                    "source_lot_id": source_line.lot_id.id, "source_expiration": source_line.lot_id.expiration_date,
                })
                allocated[source_line.id] = allocated.get(source_line.id, 0) + quantity
                remaining -= quantity
        if not values:
            raise ValidationError("Không có lượng thực xuất chưa phân bổ cho chuyến này.")
        Count._gs25_create_snapshot(values)
        self.env["gs25.receiving.dispatch.allocation"]._gs25_save_allocations(allocated)

    def _gs25_open_lines(self, model, title):
        self.ensure_one()
        self.check_access("read")
        if not self.env.user.has_group("gs25_receiving.group_receiving_user") or not self.gs25_receipt_scope:
            raise AccessError("Bạn không có quyền xem kết quả tiếp nhận của phiếu này.")
        return {
            "type": "ir.actions.act_window", "name": title, "res_model": model, "view_mode": "list,form",
            "domain": [("picking_id", "=", self.id)], "context": {"default_picking_id": self.id},
        }

    def action_gs25_count_lines(self):
        action = self._gs25_open_lines("gs25.receiving.count.line", "Dòng kiểm đếm")
        action.update(
            search_view_id=[self.env.ref("gs25_receiving.view_receiving_count_search").id, "Tìm dòng kiểm đếm"],
            views=[(self.env.ref("gs25_receiving.view_receiving_count_list").id, "list"),
                   (self.env.ref("gs25_receiving.view_receiving_count_form").id, "form")],
        )
        action["context"].update(search_default_gs25_current=1, gs25_count_revision=self.gs25_count_revision)
        return action

    def action_gs25_quality_lines(self):
        return self._gs25_open_lines("gs25.receiving.quality.line", "Kết quả chất lượng")

    def action_gs25_open_dx(self):
        self.ensure_one()
        self.check_access("read")
        if not self.gs25_receipt_scope:
            raise AccessError("Phiếu không thuộc phạm vi Receiving.")
        self.gs25_proposal_id.check_access("read")
        return {"type": "ir.actions.act_window", "name": "Đề xuất đặt hàng", "view_mode": "form",
                "res_model": "gs25.replenishment.proposal", "res_id": self.gs25_proposal_id.id}

    def action_gs25_open_dispatch(self):
        self.ensure_one()
        self.check_access("read")
        if not self.gs25_receipt_scope:
            raise AccessError("Phiếu không thuộc phạm vi Receiving.")
        dispatches = self.gs25_dispatch_ids
        dispatches.check_access("read")
        return {
            "type": "ir.actions.act_window", "name": "Chứng từ xuất kho tổng",
            "res_model": "stock.picking", "view_mode": "list,form",
            "views": [(self.env.ref("gs25_receiving.view_receiving_dispatch_list").id, "list"),
                      (self.env.ref("gs25_receiving.view_receiving_picking_form").id, "form")],
            "domain": [("id", "in", dispatches.ids)],
        }

    def _gs25_current_count(self):
        self.ensure_one()
        return self.gs25_count_line_ids.filtered(lambda line: line.revision == self.gs25_count_revision)

    def _gs25_current_quality(self):
        self.ensure_one()
        return self.gs25_quality_line_ids.filtered(lambda line: line.revision == self.gs25_quality_revision)

    def action_gs25_confirm_count(self):
        self.ensure_one()
        self._gs25_lock_receiving()
        lines = self._gs25_current_count()
        if not self.gs25_received_at or self.gs25_count_state == "confirmed":
            raise ValidationError("Chỉ xác nhận lần kiểm đếm đang mở.")
        if not lines or any(not line.is_counted for line in lines):
            raise ValidationError("Hãy kiểm đếm đầy đủ tất cả dòng, kể cả dòng thực nhận bằng 0.")
        lines._gs25_check_count_quantities()
        lines._gs25_stamp_count()
        self._gs25_write_receipt({"gs25_count_state": "confirmed"})
        self._gs25_receiving_log("Đã xác nhận kết quả kiểm đếm lần %s." % self.gs25_count_revision)
        self._gs25_after_count_confirmed(lines)

    def _gs25_after_count_confirmed(self, lines):
        """Điểm mở rộng lập hồ sơ SL theo phiếu và phiên bản đã khóa."""

    def _gs25_after_quality_confirmed(self, lines):
        """Điểm mở rộng lập hồ sơ KĐ theo phiếu và phiên bản đã khóa."""

    def _gs25_reopen_receiving(self, operation, reason):
        self.ensure_one()
        self._gs25_lock_receiving(manager=True)
        reason = (reason or "").strip()
        if not reason or not self.gs25_received_at:
            raise ValidationError("Cần lý do và phiếu đã bắt đầu tiếp nhận.")
        if operation == "recount":
            self._gs25_open_count_revision(reason)
        else:
            if self.gs25_quality_state != "confirmed":
                raise ValidationError("Chỉ yêu cầu kiểm tra lại sau khi đã xác nhận chất lượng.")
            self._gs25_write_receipt({
                "gs25_quality_state": "recheck", "gs25_quality_revision": self.gs25_quality_revision + 1,
            })
            self._gs25_receiving_log(Markup("Yêu cầu kiểm tra chất lượng lại. Lý do: %s") % reason)

    def _gs25_open_count_revision(self, reason):
        if self.gs25_count_state != "confirmed":
            raise ValidationError("Chỉ yêu cầu đếm lại sau khi đã xác nhận kiểm đếm.")
        self._gs25_current_count().sudo()._gs25_copy_revision(self.gs25_count_revision + 1)
        self._gs25_write_receipt({
            "gs25_count_state": "open", "gs25_count_revision": self.gs25_count_revision + 1,
            "gs25_quality_state": "recheck", "gs25_quality_revision": self.gs25_quality_revision + 1,
        })
        self._gs25_receiving_log(Markup("Yêu cầu kiểm đếm lại. Lý do: %s") % reason)

    def action_gs25_prepare_quality(self):
        self.ensure_one()
        self._gs25_lock_receiving()
        if not self.gs25_received_at or self.gs25_quality_state == "confirmed":
            raise ValidationError("Chỉ lập dòng chất lượng cho lần kiểm tra đang mở.")
        lines = self._gs25_current_count().filtered(lambda line: line.is_counted and line.counted_qty > 0)
        remaining = lines - self._gs25_current_quality().count_line_id
        if remaining:
            self.env["gs25.receiving.quality.line"].create([
                {"count_line_id": line.id} for line in remaining
            ])
        return self.action_gs25_quality_lines()

    def action_gs25_confirm_quality(self):
        self.ensure_one()
        self._gs25_lock_receiving()
        if self.gs25_count_state != "confirmed" or self.gs25_quality_state == "confirmed":
            raise ValidationError("Cần xác nhận kiểm đếm trước khi chốt lần kiểm tra chất lượng đang mở.")
        lines = self._gs25_current_quality()
        for count in self._gs25_current_count():
            inspections = lines.filtered(lambda line: line.count_line_id == count)
            if float_compare(
                sum(inspections.mapped("accepted_qty")) + sum(inspections.mapped("rejected_qty")),
                count.counted_qty, precision_rounding=count.uom_id.rounding,
            ):
                raise ValidationError("Tổng số lượng đã kiểm tra phải bằng số thực nhận của từng dòng.")
        lines._gs25_validate_and_stamp_quality()
        self._gs25_write_receipt({"gs25_quality_state": "confirmed"})
        self._gs25_receiving_log("Đã xác nhận kiểm tra chất lượng lần %s." % self.gs25_quality_revision)
        self._gs25_after_quality_confirmed(lines)

    def _gs25_receiving_log(self, message):
        return self.sudo().message_post(
            body=message, author_id=self.env.user.partner_id.id, subtype_xmlid="mail.mt_note",
        )

    def _gs25_regular_dispatches(self):
        return super()._gs25_regular_dispatches().filtered(
            lambda picking: not picking.sudo().gs25_resolution_plan_id
        )

    def _gs25_split_dispatch_move(self, move, quantity, origins):
        values = move._split(quantity)
        if len(values) != 1:
            raise ValidationError("Không thể tách lượng chưa bàn giao theo đơn vị của dòng kho.")
        values[0].update(move_orig_ids=[Command.set(origins.ids)], move_dest_ids=[Command.clear()])
        copy = move.create(values)
        copy._action_confirm(merge=False, create_proc=False)
        return copy

    def _gs25_split_partial_dispatch_receipts(self):
        self.ensure_one()
        dispatch = self._gs25_stock_environment()
        remaining_dispatch = dispatch.backorder_ids.filtered(lambda pick: pick.state not in ("done", "cancel"))
        if not remaining_dispatch:
            return
        future = remaining_dispatch.move_ids.filtered(lambda move: move.state not in ("done", "cancel"))
        shipped = dispatch.move_ids.filtered(lambda move: move.state == "done")
        receipts = (future | shipped).move_dest_ids.picking_id.filtered(lambda pick: pick._gs25_receiving_sources())
        locks = self.env["stock.warehouse"]
        locks._gs25_lock_stock_rows(receipts, exclusive=True)
        for receipt in receipts.sorted("id"):
            if receipt.gs25_received_at or receipt.state in ("done", "cancel"):
                raise ValidationError("Phiếu NVT đã tiếp nhận. Không thể tách phần chưa bàn giao.")
            moves = receipt.move_ids.filtered(lambda move: move.state != "cancel")
            locks._gs25_lock_stock_rows(moves, exclusive=True)
            stores = receipt._gs25_store_moves(receipt.picking_type_id.warehouse_id)
            locks._gs25_lock_stock_rows(stores.picking_id, exclusive=True)
            locks._gs25_lock_stock_rows(stores, exclusive=True)
            later_in = moves.browse()
            later_store = stores.browse()
            for move in moves:
                origins = move.move_orig_ids.filtered(lambda origin: origin.state != "cancel")
                next_origins = origins & future
                if not next_origins:
                    continue
                done_origins = origins & shipped
                if origins != (done_origins | next_origins):
                    raise ValidationError("Dòng nhận ghép nhiều chuyến. Cần đối chiếu trước khi tách.")
                store = stores.filtered(lambda row: move in row.move_orig_ids)
                if len(store) > 1 or (store and store.move_orig_ids != move):
                    raise ValidationError("Dòng lưu kho ghép nhiều nguồn. Cần đối chiếu trước khi tách.")
                if not done_origins:
                    later_in |= move
                    later_store |= store
                    continue
                unit = move.product_id.uom_id
                later_qty = sum(next_origins.mapped("product_qty"))
                if unit.compare(later_qty + sum(done_origins.mapped("product_qty")), move.product_qty):
                    raise ValidationError("Lượng đặt và lượng tách chuyến không khớp dòng nhận.")
                split = self._gs25_split_dispatch_move(move, later_qty, next_origins)
                move.write({"move_orig_ids": [Command.set(done_origins.ids)]})
                later_in |= split
                if store and unit.compare(store.product_qty, later_qty) > 0:
                    later_store |= self._gs25_split_dispatch_move(store, later_qty, split)
                elif store:
                    # An unreserved push with zero planned quantity is rebuilt on actual intake.
                    if not unit.is_zero(store.product_qty):
                        raise ValidationError("Lượng lưu kho không khớp lượng tách chuyến.")
            if later_in and later_in != moves:
                receipt._create_backorder(backorder_moves=later_in)
            for store_picking in later_store.picking_id:
                pending = later_store.filtered(lambda move: move.picking_id == store_picking)
                if pending != store_picking.move_ids.filtered(lambda move: move.state != "cancel"):
                    store_picking._create_backorder(backorder_moves=pending)

    def _gs25_notify_dispatch(self, dispatch):
        self.ensure_one()
        self.flush_recordset()
        self.env.cr.execute("SELECT id FROM stock_picking WHERE id = %s FOR UPDATE", (self.id,))
        self.invalidate_recordset()
        if self.state in ("done", "cancel") or dispatch in self.gs25_notified_dispatch_ids:
            return
        users = self.env.ref("gs25_receiving.group_receiving_user").sudo().all_user_ids.filtered(
            lambda user: user.active and not user.share and self.company_id in user.company_ids
        )
        users = users.filtered(
            lambda user: self.with_user(user).with_context(allowed_company_ids=[self.company_id.id]).has_access("read")
        )
        if not users:
            return
        action = self.env.ref("gs25_receiving.action_receiving_picking")
        dispatch_message = (
            "Kho tổng đã bàn giao %s cho %s, đơn vị vận chuyển %s."
            % (dispatch.name, self.gs25_receipt_dx, dispatch.gs25_dispatch_carrier)
            if dispatch.gs25_dispatch_handed_at else
            "Kho tổng đã xuất %s cho đề xuất %s." % (dispatch.name, self.gs25_receipt_dx)
        )
        self.sudo().with_context(mail_notify_force_send=False).message_notify(
            partner_ids=users.partner_id.ids, author_id=self.env.ref("base.partner_root").id,
            subject="GS25 - Kho tổng đã bàn giao hàng" if dispatch.gs25_dispatch_handed_at else
                    "GS25 - Kho tổng đã xuất hàng",
            body=Markup(
                '<p>%s</p>'
                '<p><a href="/odoo/action-%s/%s">Xem phiếu tiếp nhận %s</a></p>'
            ) % (dispatch_message, action.id, self.id, self.name),
        )
        self._gs25_write_receipt({"gs25_notified_dispatch_ids": [Command.link(dispatch.id)]})

    def button_validate(self):
        self._gs25_check_inventory_gate()
        return super().button_validate()

    def _action_done(self):
        self._gs25_check_inventory_gate()
        pending = self.filtered(lambda picking: picking.state not in ("done", "cancel"))
        result = super()._action_done()
        for dispatch in pending.filtered(lambda picking: picking.state == "done"):
            if dispatch.gs25_dispatch_handed_at:
                dispatch._gs25_split_partial_dispatch_receipts()
            for receipt in dispatch.sudo().move_ids.move_dest_ids.picking_id.sorted("id"):
                if receipt._gs25_receiving_sources() & dispatch:
                    receipt._gs25_notify_dispatch(dispatch)
        return result
