from collections import defaultdict
from contextvars import ContextVar
from hashlib import sha256

from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import AccessError, ValidationError


_dispatch_validation = ContextVar("gs25_dispatch_validation", default=frozenset())
DISPATCH_CHECKS = {
    "gs25_check_items", "gs25_check_lots", "gs25_check_packaging", "gs25_check_ready",
}
DISPATCH_HISTORY = {
    "gs25_dispatch_received_by", "gs25_dispatch_received_at", "gs25_dispatch_checked_by",
    "gs25_dispatch_checked_at", "gs25_dispatch_signature", "gs25_dispatch_handed_by",
    "gs25_dispatch_handed_at", "gs25_dispatch_carrier",
}


class StockWarehouse(models.Model):
    _inherit = "stock.warehouse"

    gs25_store_scope = fields.Boolean(compute="_compute_gs25_store_scope", store=True)
    gs25_central_scope = fields.Boolean(compute="_compute_gs25_store_scope", store=True)

    @api.depends("company_id.gs25_store_warehouse_id", "company_id.gs25_central_warehouse_id", "code")
    def _compute_gs25_store_scope(self):
        for warehouse in self:
            store = warehouse.company_id.gs25_store_warehouse_id
            central = warehouse.company_id.gs25_central_warehouse_id
            warehouse.gs25_store_scope = warehouse == store if store else warehouse.code == "NVT"
            warehouse.gs25_central_scope = warehouse == central if central else warehouse.code == "DW"


class StockPicking(models.Model):
    _inherit = "stock.picking"

    gs25_proposal_id = fields.Many2one(
        "gs25.replenishment.proposal",
        string="Phiếu đề xuất GS25",
        readonly=True,
        index=True,
        check_company=True,
        ondelete="restrict",
    )
    gs25_dispatch_received_by = fields.Many2one("res.users", string="Người tiếp nhận", readonly=True, copy=False)
    gs25_dispatch_received_at = fields.Datetime(string="Tiếp nhận lúc", readonly=True, copy=False)
    gs25_dispatch_checked_by = fields.Many2one("res.users", string="Người kiểm tra", readonly=True, copy=False)
    gs25_dispatch_checked_at = fields.Datetime(string="Kiểm tra lúc", readonly=True, copy=False)
    gs25_dispatch_handed_by = fields.Many2one("res.users", string="Người bàn giao", readonly=True, copy=False)
    gs25_dispatch_handed_at = fields.Datetime(string="Bàn giao lúc", readonly=True, copy=False)
    gs25_dispatch_carrier = fields.Char(string="Đơn vị vận chuyển", readonly=True, copy=False)
    gs25_dispatch_signature = fields.Char(readonly=True, copy=False)
    gs25_check_items = fields.Boolean(string="Đã kiểm tra sản phẩm và số lượng", copy=False)
    gs25_check_lots = fields.Boolean(string="Đã kiểm tra lô và hạn sử dụng", copy=False)
    gs25_check_packaging = fields.Boolean(string="Bao bì đạt yêu cầu", copy=False)
    gs25_check_ready = fields.Boolean(string="Hàng đã sẵn sàng bàn giao", copy=False)
    gs25_dispatch_needs_lots = fields.Boolean(compute="_compute_gs25_dispatch_workflow")
    gs25_dispatch_workflow = fields.Boolean(compute="_compute_gs25_dispatch_workflow")
    gs25_dispatch_operator = fields.Boolean(compute="_compute_gs25_dispatch_workflow")
    gs25_dispatch_progress = fields.Selection([
        ("request", "Chờ tiếp nhận"), ("preparing", "Đang chuẩn bị"), ("checked", "Đã kiểm tra"),
        ("handed", "Đã bàn giao"), ("legacy", "Đã xuất trước khi ghi nhận bàn giao"), ("cancel", "Đã hủy"),
    ], string="Tiến độ cung ứng", compute="_compute_gs25_dispatch_workflow")

    def _gs25_regular_dispatches(self):
        return self._gs25_dx_dispatches().with_env(self.env)

    @api.depends("gs25_proposal_id", "picking_type_id", "location_dest_id", "state",
                 "gs25_dispatch_received_at", "gs25_dispatch_checked_at", "gs25_dispatch_handed_at",
                 "move_ids.product_id.tracking", "move_ids.product_id.use_expiration_date")
    @api.depends_context("uid", "company")
    def _compute_gs25_dispatch_workflow(self):
        dispatches = self._gs25_regular_dispatches()
        operator = self.env.user.has_group("gs25_replenishment.group_gs25_replenishment_central")
        for picking in self:
            picking.gs25_dispatch_workflow = picking in dispatches
            picking.gs25_dispatch_operator = picking in dispatches and operator and picking.company_id in self.env.companies
            picking.gs25_dispatch_needs_lots = any(
                product.tracking != "none" or product.use_expiration_date
                for product in picking.move_ids.product_id
            )
            picking.gs25_dispatch_progress = (
                "handed" if picking.gs25_dispatch_handed_at else
                "legacy" if picking.state == "done" else
                "cancel" if picking.state == "cancel" else
                "checked" if picking.gs25_dispatch_checked_at else
                "preparing" if picking.gs25_dispatch_received_at else "request"
            ) if picking in dispatches else False

    def _gs25_lock_dispatch(self):
        self.check_access("write")
        self._gs25_check_dx_dispatch_actor()
        warehouse = self.env["stock.warehouse"]
        warehouse._gs25_lock_stock_rows(self, exclusive=True)
        self.check_access("write")
        self._gs25_check_dx_dispatch_actor()

    def _gs25_open_dispatch(self):
        self.ensure_one()
        self._gs25_lock_dispatch()
        if self not in self._gs25_regular_dispatches() or self.state in ("done", "cancel"):
            raise ValidationError("Chỉ thao tác trên phiếu xuất cung ứng DW chưa hoàn tất.")

    def action_gs25_receive_dispatch(self):
        self._gs25_open_dispatch()
        if self.gs25_dispatch_received_at:
            raise ValidationError("Yêu cầu cung ứng đã được tiếp nhận.")
        super(StockPicking, self).write({
            "gs25_dispatch_received_by": self.env.uid, "gs25_dispatch_received_at": fields.Datetime.now(),
        })

    def _gs25_dispatch_moves(self):
        return self.move_ids.filtered(lambda move: move.state not in ("done", "cancel")).sorted("id")

    def action_gs25_reserve_dispatch(self):
        self._gs25_open_dispatch()
        if not self.gs25_dispatch_received_at:
            raise ValidationError("Hãy tiếp nhận yêu cầu trước khi soạn lại hàng theo FEFO.")
        warehouse = self.company_id._gs25_get_central_warehouse()
        moves = self._gs25_dispatch_moves()
        warehouse._gs25_lock_stock_rows(moves, exclusive=True)
        warehouse._gs25_lock_stock_rows(moves.move_line_ids, exclusive=True)
        moves.picked = False
        moves._do_unreserve()
        stock = warehouse._gs25_qualified_stock(moves.product_id, supply=True, lock=True)
        available = warehouse._gs25_qualified_allocations(moves.product_id, stock)
        for move in moves:
            product = move.product_id
            allocation, _assigned = warehouse._gs25_take_qualified_stock(
                product, available[product.id], move.product_qty,
            )
            if allocation:
                warehouse._gs25_reserve_qualified_move(move, allocation)
        self.write(dict.fromkeys(DISPATCH_CHECKS, False))

    def _gs25_dispatch_fingerprint(self):
        moves = self._gs25_dispatch_moves()
        payload = [
            (move.id, move.product_id.id, move.product_uom.id, move.product_uom_qty,
             [(row.id, row.product_id.id, row.product_uom_id.id, row.quantity, row.location_id.id,
               row.location_dest_id.id, row.lot_id.id, str(row.lot_id.expiration_date), row.owner_id.id,
               row.package_id.id, row.result_package_id.id, row.picked)
              for row in move.move_line_ids.sorted("id")])
            for move in moves
        ]
        return sha256(repr(payload).encode()).hexdigest()

    def _gs25_check_dispatch_stock(self, warehouse):
        moves = self._gs25_dispatch_moves()
        warehouse._gs25_lock_stock_rows(moves, exclusive=True)
        warehouse._gs25_lock_stock_rows(moves.move_line_ids, exclusive=True)
        proposal = self.sudo().gs25_proposal_id
        requested, quantities = defaultdict(float), defaultdict(float)
        assigned = defaultdict(lambda: defaultdict(float))
        for move in moves:
            line = move.sudo().gs25_proposal_line_id
            product, unit = move.product_id, move.product_id.uom_id
            if (not line or line.proposal_id != proposal or product != line.product_id
                    or move.location_id != self.location_id or move.location_dest_id != self.location_dest_id
                    or move.gs25_proposal_id != proposal):
                raise ValidationError("Dòng hàng %s không khớp yêu cầu cung ứng đã duyệt." % product.display_name)
            requested[line.id] += move.product_qty
            approved = line.uom_id._compute_quantity(line.approved_qty, unit, round=False)
            if unit.compare(requested[line.id], approved) > 0 or unit.compare(move.quantity, move.product_uom_qty) > 0:
                raise ValidationError("Số lượng %s vượt yêu cầu cung ứng đã duyệt." % product.display_name)
            for row in move.move_line_ids.filtered("quantity"):
                if (row.product_id != product or row.location_dest_id != self.location_dest_id
                        or row.owner_id or row.package_id or row.result_package_id or row.lot_name
                        or unit.compare(row.quantity_product_uom, 0) <= 0):
                    raise ValidationError("Dòng soạn hàng %s có dữ liệu nguồn không hợp lệ." % product.display_name)
                key = (row.location_id.id, row.lot_id.id or False)
                assigned[product.id][key] += row.quantity_product_uom
                quantities[product.id] += row.quantity_product_uom
        if not quantities:
            raise ValidationError("Cần ghi số lượng thực tế bàn giao trước khi kiểm tra.")
        credit = {(location, product, lot): qty for product, rows in assigned.items()
                  for (location, lot), qty in rows.items()}
        stock = warehouse._gs25_qualified_stock(moves.product_id, supply=True, lock=True, own_reservation=credit)
        available = warehouse._gs25_qualified_allocations(moves.product_id, stock)
        for product in moves.product_id:
            actual = assigned[product.id]
            expected = defaultdict(float)
            allocation, total = warehouse._gs25_take_qualified_stock(
                product, available[product.id], quantities[product.id],
            )
            for location, lot, qty in allocation:
                expected[location, lot] += qty
            if (product.uom_id.compare(total, quantities[product.id]) or expected.keys() != actual.keys()
                    or any(product.uom_id.compare(qty, actual[key]) for key, qty in expected.items())):
                reasons = ", ".join("%s (%s)" % item for item in sorted(stock[product.id]["reasons"]))
                raise ValidationError(
                    "%s: tồn, vị trí hoặc lô soạn không còn phù hợp FEFO và ngưỡng HSD tiếp nhận. "
                    "Hãy giữ lại hàng đủ điều kiện và kiểm tra lại. %s" % (product.display_name, reasons)
                )

    def action_gs25_check_dispatch(self):
        self._gs25_open_dispatch()
        if not self.gs25_dispatch_received_at:
            raise ValidationError("Hãy tiếp nhận yêu cầu cung ứng trước khi kiểm tra.")
        warehouse = self.company_id._gs25_get_central_warehouse()
        if (not (self.gs25_check_items and self.gs25_check_packaging and self.gs25_check_ready)
                or (self.gs25_dispatch_needs_lots and not self.gs25_check_lots)):
            raise ValidationError("Hãy xác nhận các mục kiểm tra hàng thực tế trước khi bàn giao.")
        self._gs25_check_dispatch_stock(warehouse)
        self._gs25_dispatch_moves().filtered("quantity").picked = True
        super(StockPicking, self).write({
            "gs25_dispatch_checked_by": self.env.uid, "gs25_dispatch_checked_at": fields.Datetime.now(),
            "gs25_dispatch_signature": self._gs25_dispatch_fingerprint(),
        })

    def _gs25_dx_dispatches(self):
        return self.sudo().filtered(lambda picking: picking.gs25_proposal_id and (
            picking.picking_type_id == picking.company_id._gs25_get_central_warehouse().out_type_id
            or (
                picking.picking_type_id.code == "outgoing"
                and picking.location_dest_id.usage == "transit"
            )
        ))

    def _gs25_check_dx_dispatch_actor(self, ordered_only=False):
        if self.env.uid == SUPERUSER_ID:
            return
        for picking in self._gs25_dx_dispatches():
            if ordered_only and picking.gs25_proposal_id.state != "ordered":
                continue
            central = picking.company_id._gs25_get_central_warehouse()
            if (not self.env.user.has_group("gs25_replenishment.group_gs25_replenishment_central")
                    or picking.company_id not in self.env.companies
                    or picking.gs25_proposal_id.state != "ordered"
                    or picking.picking_type_id != central.out_type_id
                    or picking.location_id != central.lot_stock_id
                    or picking.location_dest_id.usage != "transit"
                    or not picking.gs25_proposal_id.warehouse_id.gs25_store_scope):
                raise AccessError("Chỉ kho tổng được xác nhận xuất hàng trên tuyến cung ứng DX hợp lệ.")

    def write(self, vals):
        if DISPATCH_HISTORY.intersection(vals):
            raise AccessError("Mốc tiếp nhận, kiểm tra và bàn giao chỉ được ghi bởi thao tác nghiệp vụ.")
        if DISPATCH_CHECKS.intersection(vals):
            for picking in self:
                picking._gs25_open_dispatch()
                if not picking.gs25_dispatch_received_at:
                    raise ValidationError("Hãy tiếp nhận yêu cầu trước khi ghi checklist.")
            vals = dict(vals, gs25_dispatch_checked_at=False, gs25_dispatch_checked_by=False, gs25_dispatch_signature=False)
        if not self.env.su:
            if "gs25_proposal_id" in vals and any(p.gs25_proposal_id.id != vals["gs25_proposal_id"] for p in self.sudo()):
                raise AccessError("Không được tự gán phiếu đề xuất cho chứng từ kho.")
            route = {"company_id", "gs25_proposal_id", "picking_type_id", "location_id", "location_dest_id"}
            if route.intersection(vals):
                for picking in self.sudo().filtered("gs25_proposal_id"):
                    if any(key in vals and vals[key] != picking[key].id for key in route):
                        raise AccessError("Không được thay đổi tuyến hoặc liên kết của chứng từ DX.")
        if vals.get("state") == "done":
            self._gs25_check_dx_dispatch_actor()
            self._gs25_guard_dispatch_posting()
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        protected = DISPATCH_HISTORY | DISPATCH_CHECKS
        if (any("default_" + key in self.env.context for key in protected)
                or any(protected.intersection(vals) for vals in vals_list)):
            raise AccessError("Không được thiết lập checklist hoặc lịch sử bàn giao khi tạo phiếu.")
        if not self.env.su and not _dispatch_validation.get() and any(
            vals.get("gs25_proposal_id", self.env.context.get("default_gs25_proposal_id")) for vals in vals_list
        ):
            raise AccessError("Chứng từ DX được tạo từ quy trình cung ứng hoặc backorder chuẩn.")
        return super().create(vals_list)

    def button_validate(self):
        self._gs25_check_dx_dispatch_actor()
        self._gs25_validate_dispatch_batch()
        return super().button_validate()

    def action_confirm(self):
        if not self.env.su:
            self._gs25_check_dx_dispatch_actor(ordered_only=True)
        return super().action_confirm()

    def action_assign(self):
        if not self.env.su:
            self._gs25_check_dx_dispatch_actor(ordered_only=True)
        return super().action_assign()

    def _gs25_validate_dispatch_batch(self):
        dispatches = self._gs25_regular_dispatches().filtered(lambda picking: picking.state not in ("done", "cancel"))
        dispatches.sorted("id")._gs25_lock_dispatch()
        dispatches = dispatches.filtered(lambda picking: picking.state not in ("done", "cancel"))
        for picking in dispatches:
            warehouse = picking.company_id._gs25_get_central_warehouse()
            picking._gs25_check_dispatch_stock(warehouse)
            if (not picking.gs25_dispatch_signature or not picking.gs25_dispatch_checked_at
                    or picking.gs25_dispatch_signature != picking._gs25_dispatch_fingerprint()):
                raise ValidationError("Phiếu chưa kiểm tra hoặc hàng soạn đã thay đổi. Hãy xác nhận lại checklist.")
        return dispatches

    def _action_done(self):
        self._gs25_check_dx_dispatch_actor()
        dispatches = self._gs25_validate_dispatch_batch()
        if not dispatches:
            return super()._action_done()
        token = _dispatch_validation.set(_dispatch_validation.get() | frozenset(dispatches.ids))
        try:
            result = super()._action_done()
            completed = dispatches.filtered(lambda picking: picking.state == "done")
            super(StockPicking, completed).write({
                "gs25_dispatch_handed_by": self.env.uid, "gs25_dispatch_handed_at": fields.Datetime.now(),
                "gs25_dispatch_carrier": "Samsung SDS",
            })
            return result
        finally:
            _dispatch_validation.reset(token)

    def _gs25_guard_dispatch_posting(self):
        if set(self._gs25_regular_dispatches().ids) - _dispatch_validation.get():
            raise AccessError("Xác nhận bàn giao bằng thao tác trên phiếu xuất DW.")

    def _gs25_guard_dispatch_edit(self):
        dispatches = self._gs25_regular_dispatches().filtered(lambda pick: pick.id not in _dispatch_validation.get())
        if any(pick.state == "done" for pick in dispatches):
            raise AccessError("Không được sửa hàng hóa trên phiếu xuất DW đã hoàn tất.")
        if not self.env.su:
            dispatches._gs25_check_dx_dispatch_actor()


class StockMove(models.Model):
    _inherit = "stock.move"

    gs25_proposal_id = fields.Many2one(
        "gs25.replenishment.proposal",
        string="Phiếu đề xuất GS25",
        readonly=True,
        index=True,
        check_company=True,
        ondelete="restrict",
    )

    gs25_proposal_line_id = fields.Many2one(
        "gs25.replenishment.proposal.line",
        string="Dòng đề xuất GS25",
        readonly=True,
        index=True,
        ondelete="restrict",
    )

    def write(self, vals):
        if {"quantity", "product_uom_qty", "product_uom", "product_id", "picked", "move_line_ids",
            "location_id", "location_dest_id", "picking_id", "move_orig_ids", "move_dest_ids"}.intersection(vals):
            self.picking_id._gs25_guard_dispatch_edit()
        if not self.env.su:
            planned = {"product_id", "product_uom", "product_uom_qty", "gs25_proposal_line_id"}
            if planned.intersection(vals) and (
                set(self.picking_id._gs25_regular_dispatches().ids) - _dispatch_validation.get()
            ):
                raise AccessError("Giữ nguyên yêu cầu đã duyệt. Hãy nhập số lượng soạn ở dòng thao tác của phiếu xuất.")
            route = {"company_id", "gs25_proposal_id", "gs25_proposal_line_id", "location_id", "location_dest_id"}
            if route.intersection(vals):
                for move in self.sudo().filtered(lambda move: move.picking_id.gs25_proposal_id):
                    if any(key in vals and vals[key] != move[key].id for key in route):
                        raise AccessError("Không được thay đổi tuyến hoặc liên kết của dịch chuyển DX.")
            if "picking_id" in vals:
                target = self.env["stock.picking"].sudo().browse(vals["picking_id"])
                if self.sudo().filtered(lambda move: move.picking_id.gs25_proposal_id
                                         and move.picking_id.gs25_proposal_id != target.gs25_proposal_id):
                    raise AccessError("Không được tách dịch chuyển khỏi chứng từ cung ứng DX.")
        if vals.get("state") == "done":
            self.picking_id._gs25_check_dx_dispatch_actor()
            self.picking_id._gs25_guard_dispatch_posting()
        return super().write(vals)

    def _action_done(self, cancel_backorder=False):
        self.picking_id._gs25_check_dx_dispatch_actor()
        self.picking_id._gs25_guard_dispatch_posting()
        return super()._action_done(cancel_backorder=cancel_backorder)

    def _prepare_procurement_values(self):
        values = super()._prepare_procurement_values()
        if self.gs25_proposal_id:
            values.update({
                "gs25_proposal_id": self.gs25_proposal_id.id,
                "gs25_proposal_line_id": self.gs25_proposal_line_id.id,
            })
        return values

    def _key_assign_picking(self):
        return (*super()._key_assign_picking(), self.gs25_proposal_id.id)

    def _search_picking_for_assignation_domain(self):
        domain = super()._search_picking_for_assignation_domain()
        return domain + [("gs25_proposal_id", "=", self.gs25_proposal_id.id or False)]

    def _get_new_picking_values(self):
        values = super()._get_new_picking_values()
        values["gs25_proposal_id"] = self.gs25_proposal_id.id or False
        return values

    def _prepare_merge_moves_distinct_fields(self):
        return super()._prepare_merge_moves_distinct_fields() + [
            "gs25_proposal_id", "gs25_proposal_line_id",
        ]


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    @api.model_create_multi
    def create(self, vals_list):
        picking_ids = {vals.get("picking_id", self.env.context.get("default_picking_id")) for vals in vals_list}
        move_ids = {vals.get("move_id", self.env.context.get("default_move_id")) for vals in vals_list}
        moves = self.env["stock.move"].browse(sorted(set(filter(None, move_ids))))
        picking = self.env["stock.picking"].browse(sorted(set(filter(None, picking_ids))))
        (picking | moves.picking_id)._gs25_guard_dispatch_edit()
        return super().create(vals_list)

    def write(self, vals):
        if {"quantity", "product_id", "product_uom_id", "lot_id", "lot_name", "location_id", "location_dest_id",
            "owner_id", "package_id", "result_package_id", "picked", "picking_id", "move_id"}.intersection(vals):
            destination = self.env["stock.picking"].browse(vals.get("picking_id"))
            move = self.env["stock.move"].browse(vals.get("move_id"))
            (self.picking_id | self.move_id.picking_id | destination | move.picking_id)._gs25_guard_dispatch_edit()
        return super().write(vals)

    def unlink(self):
        (self.picking_id | self.move_id.picking_id)._gs25_guard_dispatch_edit()
        return super().unlink()

    def _action_done(self):
        (self.picking_id | self.move_id.picking_id)._gs25_check_dx_dispatch_actor()
        (self.picking_id | self.move_id.picking_id)._gs25_guard_dispatch_posting()
        return super()._action_done()


class StockRule(models.Model):
    _inherit = "stock.rule"

    def run_scheduler(self, use_new_cursor=False, company_id=False):
        if not self.env.su and not self.env.user.has_group("stock.group_stock_manager"):
            raise AccessError("Chỉ quản trị viên Inventory được chạy trình lên lịch kho.")
        return super().run_scheduler(use_new_cursor=use_new_cursor, company_id=company_id)

    def _get_custom_move_fields(self):
        return super()._get_custom_move_fields() + [
            "gs25_proposal_id", "gs25_proposal_line_id",
        ]
