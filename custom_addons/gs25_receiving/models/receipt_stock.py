from collections import defaultdict
from contextlib import contextmanager
from contextvars import ContextVar

from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import format_datetime

from .receiving_line import _check_quantity


# The allowed native picking is held server-side, never in user-supplied context.
_stock_execution = ContextVar("gs25_receipt_stock_execution", default=frozenset())


@contextmanager
def _native_execution(pickings):
    token = _stock_execution.set(_stock_execution.get() | frozenset(pickings.ids))
    try:
        yield
    finally:
        _stock_execution.reset(token)


def _lock_stock_records(records):
    if not records:
        return
    records.flush_recordset()
    queries = {
        "stock.picking": "SELECT id FROM stock_picking WHERE id IN %s ORDER BY id FOR UPDATE",
        "stock.move": "SELECT id FROM stock_move WHERE id IN %s ORDER BY id FOR UPDATE",
        "stock.move.line": "SELECT id FROM stock_move_line WHERE id IN %s ORDER BY id FOR UPDATE",
    }
    records.env.cr.execute(queries[records._name], (tuple(records.ids),))
    records.invalidate_recordset()


class StockPicking(models.Model):
    _inherit = "stock.picking"

    gs25_inventory_receipt_id = fields.Many2one(
        "stock.picking", readonly=True, copy=False, index=True, ondelete="restrict",
        string="Phiếu tiếp nhận nguồn",
    )
    gs25_inventory_destination = fields.Selection(
        [("store", "Lưu kho"), ("quarantine", "Cách ly")], readonly=True, copy=False, string="Mục đích điều chuyển",
    )
    gs25_inventory_transfer_ids = fields.One2many(
        "stock.picking", "gs25_inventory_receipt_id", readonly=True, copy=False,
        string="Chứng từ lưu kho và cách ly",
    )
    gs25_inventory_posted_by = fields.Many2one("res.users", readonly=True, copy=False, string="Người ghi nhận nhập")
    gs25_inventory_posted_at = fields.Datetime(readonly=True, copy=False, string="Thời điểm ghi nhận nhập")
    gs25_can_finish_intake = fields.Boolean(compute="_compute_gs25_inventory_actions")
    gs25_can_finish_store = fields.Boolean(compute="_compute_gs25_inventory_actions")
    gs25_inventory_detail = fields.Html(compute="_compute_gs25_inventory_detail", string="Chi tiết hàng điều chuyển")
    gs25_intake_kind = fields.Selection([
        ("store", "Ghi nhận nhập kho"), ("both", "Ghi nhận nhập và cách ly"),
        ("quarantine", "Ghi nhận cách ly"), ("physical", "Giữ vật lý, chưa ghi tồn"),
        ("blocked", "Kiểm tra điều kiện ghi nhận"),
    ], compute="_compute_gs25_intake_kind")

    @api.depends("gs25_can_finish_intake")
    @api.depends_context("uid")
    def _compute_gs25_intake_kind(self):
        for picking in self:
            picking.gs25_intake_kind = False
            if not picking.gs25_can_finish_intake:
                continue
            try:
                picking._gs25_check_receiving()
                allocations = picking._gs25_stock_environment()._gs25_receipt_allocations()
                picking.gs25_intake_kind = picking._gs25_intake_kind(allocations)
            except ValidationError:
                picking.gs25_intake_kind = "blocked"
            except AccessError:
                continue

    @api.model
    def _gs25_intake_kind(self, allocations):
        store = any(sold for _qc, sold, _held, _pending, _exception in allocations)
        quarantine = any(held for _qc, _sold, held, _pending, _exception in allocations)
        if quarantine:
            return "both" if store else "quarantine"
        return "store" if store else "physical"

    @api.model
    def _gs25_inventory_ux_table(self, columns, rows):
        header = Markup("").join(Markup('<th scope="col">%s</th>') % label for label in columns)
        body = Markup("").join(
            Markup("<tr>%s</tr>") % Markup("").join(Markup("<td>%s</td>") % value for value in row)
            for row in rows
        )
        return Markup('<table class="table table-sm table-striped"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>') % (
            header, body,
        )

    @api.depends("gs25_inventory_receipt_id", "move_line_ids.quantity", "move_line_ids.lot_id.expiration_date",
                 "move_line_ids.location_id", "move_line_ids.location_dest_id")
    @api.depends_context("uid", "lang", "tz")
    def _compute_gs25_inventory_detail(self):
        for picking in self:
            picking.gs25_inventory_detail = False
            if not picking.gs25_inventory_receipt_id or not picking.has_access("read"):
                continue
            lines = picking.move_line_ids
            if not lines.has_access("read"):
                continue
            rows = [(
                line.product_id.display_name, "%g %s" % (line.quantity, line.product_uom_id.name),
                line.lot_id.name or "Không theo lô",
                format_datetime(self.env, line.lot_id.expiration_date) if line.lot_id.expiration_date else "—",
                line.location_id.complete_name, line.location_dest_id.complete_name,
            ) for line in lines]
            if rows:
                picking.gs25_inventory_detail = self._gs25_inventory_ux_table(
                    ("Sản phẩm", "Số lượng", "Lô hàng", "Hạn sử dụng", "Vị trí nguồn", "Vị trí đích"), rows,
                )

    def _gs25_receiving_protected_fields(self):
        return super()._gs25_receiving_protected_fields() | {
            "gs25_inventory_receipt_id", "gs25_inventory_destination", "gs25_inventory_transfer_ids",
            "gs25_inventory_posted_by", "gs25_inventory_posted_at",
        }

    @api.depends("gs25_receiving_state", "state", "gs25_inventory_transfer_ids.state",
                 "gs25_inventory_transfer_ids.gs25_inventory_destination", "gs25_inventory_completed")
    @api.depends_context("uid")
    def _compute_gs25_inventory_actions(self):
        member = self.env.user.has_group("gs25_receiving.group_receiving_user")
        for picking in self:
            picking.gs25_can_finish_intake = member and picking.gs25_receiving_state == "ready" and picking.state != "done"
            picking.gs25_can_finish_store = member and picking.gs25_inventory_completed and bool(
                picking.sudo().gs25_inventory_transfer_ids.filtered(
                    lambda p: p.gs25_inventory_destination == "store" and p.state not in ("done", "cancel")
                )
            )

    def _gs25_managed_store_origins(self):
        self.ensure_one()
        warehouse = self.picking_type_id.warehouse_id
        if not warehouse or not warehouse.gs25_store_scope or self.picking_type_id != warehouse.store_type_id:
            return self.browse()
        return self.move_ids.move_orig_ids.picking_id.filtered(
            lambda p: p.gs25_received_at or (p.state not in ("done", "cancel") and p._gs25_receiving_sources())
        )

    def _gs25_check_inventory_gate(self):
        for picking in self.sudo().filtered(lambda p: p.state != "done" and p.id not in _stock_execution.get()):
            if picking._gs25_is_managed_stock():
                raise ValidationError("Dùng thao tác ghi nhận nhập hoặc lưu kho trên phiếu GS25 Receiving.")

    def _gs25_check_dx_dispatch_actor(self, ordered_only=False):
        # RC-4 authorizes the specific agreed exception before entering native stock execution.
        authorized_resolution = self.sudo().filtered(
            lambda picking: picking.id in _stock_execution.get() and picking.gs25_resolution_plan_id
        )
        return super(StockPicking, self - authorized_resolution)._gs25_check_dx_dispatch_actor(ordered_only=ordered_only)

    def _gs25_is_managed_stock(self):
        self.ensure_one()
        return (self.gs25_inventory_receipt_id or self.gs25_received_at
                or (self.state not in ("done", "cancel") and self._gs25_receiving_sources())
                or self._gs25_managed_store_origins())

    def write(self, vals):
        if vals.get("state") == "done":
            self._gs25_check_inventory_gate()
        return super().write(vals)

    def action_cancel(self):
        if self.sudo().filtered(
            lambda p: p.gs25_inventory_receipt_id and p.state not in ("done", "cancel")
        ):
            raise ValidationError("Chứng từ phân bổ Receiving đang hiệu lực. Không hủy trực tiếp từ Inventory.")
        return super().action_cancel()

    def _gs25_stock_environment(self):
        self.ensure_one()
        # Entry points check the actor, access, route and company before elevating.
        return self.sudo().with_context({}, allowed_company_ids=[self.company_id.id],
                                       lang=self.env.context.get("lang") or self.env.user.lang,
                                       mail_notify_force_send=False)

    def _gs25_lock_layout(self, warehouse, include_quarantine):
        self.env.cr.execute("SELECT id FROM stock_warehouse WHERE id = %s FOR SHARE", (warehouse.id,))
        warehouse.invalidate_recordset()
        locations = warehouse.wh_input_stock_loc_id | warehouse.lot_stock_id | self.location_id
        config = self.env["gs25.receiving.quarantine.config"]
        if include_quarantine:
            config = config.search([("company_id", "=", self.company_id.id)])
            if not config:
                raise ValidationError("Cần cấu hình vị trí cách ly NVT trước khi ghi nhận hàng không đạt.")
            self.env.cr.execute("SELECT id FROM gs25_receiving_quarantine_config WHERE id = %s FOR SHARE", (config.id,))
            config.invalidate_recordset()
            if not config.exists():
                raise ValidationError("Cấu hình cách ly đã thay đổi. Hãy mở lại phiếu.")
            locations |= config.root_id | config.rejected_id | config.verification_id
        ancestors = {int(node) for loc in locations for node in (loc.parent_path or "").split("/") if node}
        if ancestors:
            self.env.cr.execute("SELECT id FROM stock_location WHERE id IN %s ORDER BY id FOR SHARE", (tuple(ancestors),))
        locations.invalidate_recordset()
        if (not warehouse.active or warehouse.company_id != self.company_id or not warehouse.gs25_store_scope
                or warehouse.reception_steps != "two_steps" or not warehouse.store_type_id.active
                or any(not loc.active or loc.usage != "internal" or loc.company_id != self.company_id
                       for loc in warehouse.wh_input_stock_loc_id | warehouse.lot_stock_id)):
            raise ValidationError("Cấu hình Đầu vào và Tồn kho NVT không còn phù hợp luồng nhận hai bước.")
        if config:
            config._gs25_check_layout(warehouse)
        return config

    def _gs25_check_sales_lots(self, inspections):
        now = fields.Datetime.now()
        lots = inspections.lot_id
        if lots:
            lots.flush_recordset()
            self.env.cr.execute("SELECT id FROM stock_lot WHERE id IN %s ORDER BY id FOR SHARE", (tuple(lots.ids),))
            lots.invalidate_recordset()
        for inspection in inspections:
            lot, product = inspection.lot_id, inspection.product_id
            expiry = lot.expiration_date
            minimum = product._gs25_receiving_minimum_days(self.company_id)
            remaining = (fields.Date.context_today(self, timestamp=expiry) -
                         fields.Date.context_today(self, timestamp=now)).days if expiry else 0
            if (product.use_expiration_date or minimum or lot) and (
                (not expiry and (product.use_expiration_date or minimum))
                or (expiry and (expiry <= now or remaining < minimum))
            ):
                raise ValidationError("Hàng đạt không còn đáp ứng hạn sử dụng. Hãy kiểm tra lại trước khi nhập tồn bán.")

    def _gs25_receipt_allocations(self):
        self.ensure_one()
        if self.gs25_count_state != "confirmed" or self.gs25_quality_state != "confirmed" or not self.gs25_received_at:
            raise ValidationError("Cần chốt kiểm đếm và QC của phiên bản hiện hành trước khi ghi nhận nhập.")
        counts = self._gs25_current_count()
        quality = self._gs25_current_quality()
        sources = self._gs25_receiving_sources()
        if not counts or any(not c.counted_at or not c.is_counted for c in counts):
            raise ValidationError("Kiểm đếm chưa có kết quả hiện hành hợp lệ.")
        if quality.count_line_id - counts:
            raise ValidationError("QC tham chiếu một phiên bản kiểm đếm đã lỗi thời.")
        case = self.gs25_exception_ids.filtered(lambda c: c.kind == "kd" and c._gs25_source_current())
        exceptions = case._gs25_current_lines() if case else self.env["gs25.receiving.exception.line"]
        kd_by_quality = defaultdict(lambda: self.env["gs25.receiving.exception.line"])
        for exception in exceptions:
            kd_by_quality[exception.quality_line_id.id] |= exception
        quality_by_count = {line.count_line_id.id: line for line in quality}
        result = []
        used_by_source = defaultdict(float)
        for count in counts:
            if not count.counted_qty:
                continue
            qc = quality_by_count.get(count.id)
            round_uom = count.uom_id
            if not qc or not qc.checked_at or round_uom.compare(qc.accepted_qty + qc.rejected_qty, count.counted_qty):
                raise ValidationError("Phân loại QC phải khớp số lượng thực đếm trên từng dòng hiện hành.")
            source = count.source_move_line_id
            known = (
                count.result not in ("wrong", "extra") and count.expected_product_id == count.actual_product_id
                and source and source.picking_id in sources and source.state == "done"
                and source.product_id == qc.product_id and source.location_dest_id == self.location_id
                and count.receipt_move_id in self.move_ids and count.receipt_move_id.product_id == qc.product_id
                and count.receipt_move_id.state not in ("done", "cancel")
                and source.move_id in count.receipt_move_id.move_orig_ids
                and source.lot_id == qc.lot_id
                and ((source.lot_id and qc.lot_check == "match" and source.lot_id.product_id == qc.product_id)
                     or (not source.lot_id and qc.product_id.tracking == "none" and qc.lot_check == "na"))
            )
            sold = held = 0.0
            qc_exceptions = kd_by_quality[qc.id]
            exception = qc_exceptions.filtered(lambda line: line.hold_kind == "rejected")
            if known:
                excess = max(0, round_uom.round(count.counted_qty - count.shipped_qty))
                overlap = 0
                if excess and qc.rejected_qty:
                    if not qc_exceptions or any(line.overlap_status != "verified" for line in qc_exceptions):
                        raise ValidationError("Cần xác minh phần giao nhau giữa hàng thừa và hàng không đạt.")
                    overlap = sum(qc_exceptions.mapped("overlap_qty"))
                    if round_uom.compare(overlap, excess) > 0:
                        raise ValidationError("Tổng lượng trùng giữa các nhóm QC vượt lượng hàng thừa.")
                sold = round_uom.round(qc.accepted_qty - (excess - overlap))
                held = round_uom.round(qc.failed_qty - (exception.overlap_qty if exception else 0))
                for value in (sold, held):
                    _check_quantity(value, round_uom)
                if held and (not exception or exception.hold_kind != "rejected"
                             or round_uom.compare(exception.isolated_qty, held) < 0):
                    raise ValidationError("Cần ghi nhận đã tách riêng lượng hàng không đạt đủ căn cứ đưa vào cách ly.")
                if (sold or held) and (source.owner_id or source.result_package_id or self.owner_id):
                    raise ValidationError("Chuyến có chủ sở hữu hoặc kiện kho cần xử lý riêng trước khi phân bổ Receiving.")
                if (sold or held) and (not qc.product_id.is_storable or source.company_id != self.company_id):
                    raise ValidationError("Dòng nhận không có nguồn tồn cùng công ty phù hợp.")
            if round_uom.compare(sold + held, min(count.shipped_qty, count.counted_qty)) > 0 and known:
                raise ValidationError("Phân bổ vượt lượng có căn cứ từ kho tổng.")
            if sold or held:
                used_by_source[source] += sold + held
            result.append((qc, sold, held, round_uom.round(count.counted_qty - sold - held), exception))
        if any(source.product_id.uom_id.compare(quantity, source.quantity_product_uom) > 0
               for source, quantity in used_by_source.items()):
            raise ValidationError("Lượng thực xuất trên chứng từ nguồn không còn khớp với kết quả tiếp nhận.")
        self._gs25_check_sales_lots(self.env["gs25.receiving.quality.line"].browse([
            qc.id for qc, sold, _held, _pending, _exception in result if sold
        ]))
        return result

    def _gs25_store_moves(self, warehouse):
        self.ensure_one()
        moves = self.move_ids.move_dest_ids.filtered(
            lambda m: m.picking_id.gs25_inventory_destination != "quarantine"
            or m.picking_id.gs25_inventory_receipt_id != self
        )
        if any(
            m.picking_type_id != warehouse.store_type_id or m.company_id != self.company_id
            or m.location_id != warehouse.wh_input_stock_loc_id
            or m.location_dest_id != m.picking_id._gs25_store_destination(warehouse)
            or m.location_dest_id != m.picking_id.location_dest_id
            or m.state == "done" or not m.picking_id or m.picking_id.gs25_proposal_id != self.gs25_proposal_id
            or m.move_orig_ids - self.move_ids or m.picking_id.move_ids.filtered(lambda ml: ml.state != "cancel") - moves
            for m in moves.filtered(lambda move: move.state != "cancel")
        ):
            raise ValidationError("NVT/STOR có tuyến hoặc nguồn ghép khác chuyến. Cần đối chiếu trước khi ghi nhận nhập.")
        return moves.filtered(lambda m: m.state != "cancel")

    def _gs25_rebuild_store(self, warehouse, allocations):
        # Preserve the original STOR moves. When the route has yet to generate one, use its native push.
        sale_by_move = defaultdict(list)
        for qc, sold, _held, _pending, _exception in allocations:
            if sold:
                sale_by_move[qc.count_line_id.receipt_move_id.id].append((qc, sold))
        existing = self._gs25_store_moves(warehouse)
        missing = self.move_ids.browse(list(sale_by_move)) - existing.move_orig_ids
        if missing:
            missing._push_apply()
        existing = self._gs25_store_moves(warehouse)
        if self.move_ids.browse(list(sale_by_move)) - existing.move_orig_ids:
            raise ValidationError("Tuyến chuẩn chưa tạo được NVT/STOR cho lượng đạt của chuyến.")
        store_pickings = existing.picking_id
        _lock_stock_records(store_pickings)
        _lock_stock_records(existing)
        _lock_stock_records(existing.move_line_ids)
        by_store_move = {}
        self._gs25_clear_reservations(existing)
        if len(existing) != len(existing.move_orig_ids):
            raise ValidationError("Nhiều dòng lưu kho tham chiếu cùng một dòng nhập. Cần đối chiếu trước.")
        for move in existing:
            origin = move.move_orig_ids
            if len(origin) != 1:
                raise ValidationError("Dòng lưu kho ghép nhiều dòng nhập cần đối chiếu trước.")
            entries = sale_by_move.pop(origin.id, [])
            if not entries:
                move.write({"move_orig_ids": [Command.clear()], "propagate_cancel": False})
                move._action_cancel()
                continue
            move.product_uom_qty = self._gs25_move_quantity(move, sum(qty for _qc, qty in entries))
            by_store_move[move.id] = entries
        (store_pickings.filtered(lambda p: p.state != "cancel"))._gs25_write_receipt({
            "gs25_inventory_receipt_id": self.id, "gs25_inventory_destination": "store",
        })
        self._gs25_route_store_to_storage(warehouse, existing.browse(list(by_store_move)))
        return by_store_move

    def _gs25_create_quarantine(self, warehouse, config, allocations):
        by_in_move = defaultdict(list)
        for qc, _sold, held, _pending, _exception in allocations:
            if held:
                by_in_move[qc.count_line_id.receipt_move_id].append((qc, held))
        if not by_in_move:
            return self.browse(), {}
        if not warehouse.int_type_id.active or warehouse.int_type_id.code != "internal":
            raise ValidationError("Cần loại điều chuyển nội bộ đang hoạt động của NVT.")
        for origin in by_in_move:
            if self.env["stock.rule"]._get_push_rule(origin.product_id, config.rejected_id, {
                "route_ids": origin.route_ids, "warehouse_id": warehouse,
            }):
                raise ValidationError("Vị trí cách ly có quy tắc đẩy hàng. Cần kiểm tra cấu hình trước khi nhập.")
        picking = self.create({
            "picking_type_id": warehouse.int_type_id.id, "company_id": self.company_id.id,
            "location_id": self.location_dest_id.id, "location_dest_id": config.rejected_id.id,
            "origin": self.name, "gs25_proposal_id": self.gs25_proposal_id.id,
        })
        picking._gs25_write_receipt({"gs25_inventory_receipt_id": self.id, "gs25_inventory_destination": "quarantine"})
        moves = self.env["stock.move"].create([{
            "picking_id": picking.id, "company_id": self.company_id.id,
            "location_id": self.location_dest_id.id, "location_dest_id": config.rejected_id.id,
            "product_id": origin.product_id.id, "product_uom": origin.product_id.uom_id.id,
            "product_uom_qty": sum(qty for _qc, qty in entries), "move_orig_ids": [Command.link(origin.id)],
            "gs25_proposal_id": self.gs25_proposal_id.id, "gs25_proposal_line_id": origin.gs25_proposal_line_id.id,
        } for origin, entries in by_in_move.items()])
        moves._action_confirm(merge=False, create_proc=False)
        return picking, {move.id: by_in_move[move.move_orig_ids] for move in moves}

    @api.model
    def _gs25_move_quantity(self, move, quantity):
        base_uom = move.product_id.uom_id
        converted = base_uom._compute_quantity(quantity, move.product_uom, round=False)
        _check_quantity(converted, move.product_uom)
        return converted

    @api.model
    def _gs25_clear_reservations(self, moves):
        if moves:
            moves.picked = False
            moves._do_unreserve()

    def _gs25_check_available_stock(self, entries, location, reservations=False):
        needs = defaultdict(float)
        for lines in entries.values():
            for qc, qty in lines:
                needs[qc.product_id.id, qc.lot_id.id or None] += qty
        quant_model = self.env["stock.quant"]
        quant_model.flush_model(["product_id", "location_id", "lot_id", "quantity", "reserved_quantity"])
        for (product_id, lot_id), qty in sorted(needs.items(), key=lambda item: (item[0][0], item[0][1] or 0)):
            self.env.cr.execute("""
                SELECT quantity, reserved_quantity FROM stock_quant
                WHERE location_id = %s AND product_id = %s AND lot_id IS NOT DISTINCT FROM %s
                  AND package_id IS NULL AND owner_id IS NULL
                ORDER BY id FOR UPDATE
            """, (location.id, product_id, lot_id))
            quants = self.env.cr.fetchall()
            free = sum(quantity - (reserved if reservations else 0) for quantity, reserved in quants)
            product = self.env["product.product"].browse(product_id)
            if product.uom_id.compare(free, qty) < 0:
                raise ValidationError("Tồn thực tế khả dụng của sản phẩm/lô không đủ. Không ghi nhận tồn âm.")

    def _gs25_stock_lines(self, entries, picked):
        values = []
        for move_id, lines in entries.items():
            move = self.env["stock.move"].browse(move_id)
            for qc, qty in lines:
                values.append({
                    "move_id": move.id, "picking_id": move.picking_id.id, "company_id": move.company_id.id,
                    "product_id": move.product_id.id, "product_uom_id": qc.uom_id.id,
                    "location_id": move.location_id.id, "location_dest_id": move.location_dest_id.id,
                    "lot_id": qc.lot_id.id, "quantity": qty, "picked": picked,
                    "gs25_receiving_quality_id": qc.id,
                })
        picks = self.env["stock.move"].browse(list(entries)).picking_id
        with _native_execution(picks):
            return self.env["stock.move.line"].create(values) if values else self.env["stock.move.line"]

    def _gs25_native_done(self):
        self.ensure_one()
        with _native_execution(self):
            self._sanity_check()
            # Do not manufacture a second inbound for a shortage already in transit.
            self.with_context(cancel_backorder=True)._action_done()
        if self.state != "done":
            raise ValidationError("Odoo không hoàn tất được chứng từ theo lượng đã đối chiếu.")

    def _gs25_layout_fingerprint(self, config):
        locations = config.root_id | config.rejected_id | config.verification_id
        if not config:
            return ""
        return repr((config.id, config.write_date, [(loc.id, loc.parent_path, loc.active, loc.usage,
                                                     loc.company_id.id) for loc in locations]))

    @api.model
    def _gs25_allocation_fingerprint(self, allocations):
        return repr([(qc.id, qc.lot_id.id, qc.lot_id.expiration_date, sold, held, pending,
                      exception.overlap_status if exception else False,
                      exception.isolated_qty if exception else 0)
                     for qc, sold, held, pending, exception in allocations])

    def action_gs25_open_intake(self):
        self.ensure_one()
        self._gs25_check_receiving()
        stock = self._gs25_stock_environment()
        allocations = stock._gs25_receipt_allocations()
        config = stock._gs25_lock_layout(
            stock.gs25_receipt_warehouse_id, any(held for _qc, _sale, held, _pending, _exception in allocations),
        )
        if not any(sold or held for _qc, sold, held, _pending, _exception in allocations):
            raise ValidationError("Chưa có lượng đủ căn cứ ghi tồn. Giữ kết quả thực nhận và hồ sơ để đối soát.")
        unit = self.env.ref("uom.product_uom_unit")
        unit_labels = {qc.uom_id: "Đơn vị" if qc.uom_id == unit else qc.uom_id.name
                       for qc, _sold, _held, _pending, _exception in allocations}
        summary = "\n".join(
            "%s · Lô DW %s · %s: đặt %s | xuất %s | đếm %s | lưu kho %s | cách ly Odoo %s | chưa ghi tồn %s" % (
                qc.product_id.display_name, qc.lot_id.name or "—", unit_labels[qc.uom_id],
                qc.count_line_id.ordered_qty, qc.count_line_id.shipped_qty, qc.counted_qty, sold, held, pending,
            ) for qc, sold, held, pending, _exception in allocations
        )
        columns = ("Sản phẩm", "Lô hàng", "Số lượng đặt", "Số lượng xuất", "Số lượng thực đếm",
                   "Đủ căn cứ lưu kho", "Cách ly trên Odoo", "Giữ vật lý, chưa ghi tồn", "Đơn vị tính")
        rows = [(
            qc.product_id.display_name, qc.lot_id.name or "Không theo lô",
            "%g" % qc.count_line_id.ordered_qty, "%g" % qc.count_line_id.shipped_qty, "%g" % qc.counted_qty,
            "%g" % sold, "%g" % held, "%g" % pending, unit_labels[qc.uom_id],
        ) for qc, sold, held, pending, _exception in allocations]
        kind = self._gs25_intake_kind(allocations)
        wizard = self.env["gs25.receiving.stock.operation"].create({
            "picking_id": self.id, "count_revision": self.gs25_count_revision,
            "quality_revision": self.gs25_quality_revision, "layout_fingerprint": stock._gs25_layout_fingerprint(config),
            "summary": summary, "allocation_table": self._gs25_inventory_ux_table(columns, rows), "intake_kind": kind,
            "allocation_fingerprint": stock._gs25_allocation_fingerprint(allocations),
        })
        title = dict(self._fields["gs25_intake_kind"].selection)[kind]
        return {"type": "ir.actions.act_window", "name": title, "context": {"dialog_size": "extra-large"},
                "res_model": wizard._name, "view_mode": "form", "target": "new", "res_id": wizard.id}

    def action_gs25_finalize_receipt(self):
        return self._gs25_confirm_intake()

    def _gs25_confirm_intake(self, revisions=None, layout_fingerprint=None, allocation_fingerprint=None):
        self.ensure_one()
        with self.env.cr.savepoint():
            self._gs25_lock_receiving()
            if revisions is not None and revisions != (self.gs25_count_revision, self.gs25_quality_revision):
                raise ValidationError("Kết quả kiểm đếm hoặc QC đã đổi. Hãy mở lại xác nhận nhập.")
            return self._gs25_stock_environment()._gs25_finalize_receipt(layout_fingerprint, allocation_fingerprint)

    def _gs25_finalize_receipt(self, layout_fingerprint, allocation_fingerprint):
        self.ensure_one()
        if self.gs25_inventory_completed or self.gs25_inventory_transfer_ids:
            raise ValidationError("Phiếu đã có chứng từ phân bổ. Không ghi nhận nhập lặp.")
        _lock_stock_records(self.move_ids)
        _lock_stock_records(self.move_line_ids)
        _lock_stock_records(self._gs25_current_count().source_move_line_id)
        allocations = self._gs25_receipt_allocations()
        if allocation_fingerprint is not None and allocation_fingerprint != self._gs25_allocation_fingerprint(allocations):
            raise ValidationError("Dữ liệu phân bổ đã đổi từ lúc xem trước. Hãy mở lại xác nhận nhập.")
        inbound = defaultdict(list)
        for qc, sold, held, _pending, _exception in allocations:
            if sold or held:
                inbound[qc.count_line_id.receipt_move_id.id].append((qc, sold + held))
        if not inbound:
            raise ValidationError("Chưa có lượng đủ căn cứ ghi tồn. Giữ kết quả thực nhận và hồ sơ để đối soát.")
        warehouse = self.gs25_receipt_warehouse_id
        config = self._gs25_lock_layout(warehouse, any(held for _qc, _sold, held, _pending, _exception in allocations))
        if layout_fingerprint is not None and layout_fingerprint != self._gs25_layout_fingerprint(config):
            raise ValidationError("Cấu hình cách ly đã đổi từ lúc xem trước. Hãy mở lại xác nhận nhập.")
        for move in self.move_ids.filtered(lambda m: m.state != "cancel"):
            if (move.state == "done" or move.location_id != self.location_id
                    or move.location_dest_id != self.location_dest_id or move.company_id != self.company_id):
                raise ValidationError("Dòng nhập có trạng thái hoặc vị trí khác phiếu tiếp nhận.")
        store_entries = self._gs25_rebuild_store(warehouse, allocations)
        quarantine, quarantine_entries = self._gs25_create_quarantine(warehouse, config, allocations)
        self._gs25_clear_reservations(self.move_ids.filtered(lambda m: m.state != "cancel"))
        self._gs25_check_available_stock(inbound, self.location_id, reservations=True)
        self._gs25_stock_lines(inbound, picked=True)
        self._gs25_native_done()
        downstream = self.env["stock.move"].browse(list(store_entries) + list(quarantine_entries))
        self._gs25_clear_reservations(downstream)
        self._gs25_check_available_stock(store_entries | quarantine_entries, self.location_dest_id, reservations=True)
        if quarantine:
            self._gs25_stock_lines(quarantine_entries, picked=True)
            quarantine._gs25_native_done()
        # Native completion may assign linked moves. Rebuild only this receipt's exact lot reservations.
        store_moves = self.env["stock.move"].browse(list(store_entries))
        self._gs25_clear_reservations(store_moves)
        self._gs25_check_available_stock(store_entries, self.location_dest_id, reservations=True)
        self._gs25_stock_lines(store_entries, picked=False)
        for qc, sold, held, pending, exception in allocations:
            qc._gs25_set_posted_quantities(sold, held, pending)
            if held:
                exception._gs25_set_quarantine_posted(quarantine, held)
        self._gs25_write_receipt({
            "gs25_inventory_completed": True, "gs25_inventory_posted_by": self.env.uid,
            "gs25_inventory_posted_at": fields.Datetime.now(),
        })
        messages = {
            "store": "Đã ghi nhận NVT/IN cho hàng đạt. NVT/STOR cần xác nhận riêng.",
            "both": "Đã ghi nhận NVT/IN và điều chuyển cách ly có đủ căn cứ. NVT/STOR cần xác nhận riêng.",
            "quarantine": "Đã ghi nhận điều chuyển cách ly cho lượng đủ căn cứ.",
        }
        self._gs25_receiving_log(messages[self._gs25_intake_kind(allocations)])
        return True

    def action_gs25_store_accepted(self):
        self.ensure_one()
        if not self.env.user.has_group("gs25_receiving.group_receiving_user"):
            raise AccessError("Chỉ vai trò tiếp nhận NVT được xác nhận lưu kho.")
        self.check_access("read")
        with self.env.cr.savepoint():
            _lock_stock_records(self)
            self.check_access("read")
            if self.company_id not in self.env.companies:
                raise AccessError("Phiếu nằm ngoài công ty được phép.")
            return self._gs25_stock_environment()._gs25_store_accepted()

    def _gs25_store_accepted(self):
        self.ensure_one()
        if (self.state != "done" or not self.gs25_inventory_completed or not self._gs25_receiving_sources()
                or self.gs25_count_state != "confirmed" or self.gs25_quality_state != "confirmed"):
            raise ValidationError("Phiếu nhập chưa ghi tồn hợp lệ hoặc kết quả nguồn không còn hiệu lực.")
        warehouse = self.gs25_receipt_warehouse_id
        self._gs25_lock_layout(warehouse, False)
        self.env["stock.picking"].flush_model()
        stores = self.gs25_inventory_transfer_ids.filtered(lambda p: p.gs25_inventory_destination == "store")
        if not stores or any(p.state in ("done", "cancel") for p in stores):
            raise ValidationError("Không có chứng từ lưu kho đang chờ hoặc chứng từ đã thay đổi.")
        _lock_stock_records(stores)
        self._gs25_check_store_locations(warehouse, stores)
        moves = self._gs25_store_moves(warehouse)
        if moves.picking_id != stores:
            raise ValidationError("Liên kết lưu kho đã thay đổi. Cần đối chiếu chứng từ.")
        _lock_stock_records(moves)
        _lock_stock_records(moves.move_line_ids)
        approved = self._gs25_current_quality().filtered("gs25_sale_qty")
        self._gs25_check_sales_lots(approved)
        expected = defaultdict(list)
        for qc in approved:
            destinations = moves.filtered(lambda m: m.move_orig_ids == qc.count_line_id.receipt_move_id)
            if len(destinations) != 1:
                raise ValidationError("Không xác định được dòng lưu kho chính xác theo kết quả QC.")
            expected[destinations.id].append((qc, qc.gs25_sale_qty))
        if set(expected) != set(moves.ids):
            raise ValidationError("NVT/STOR có dòng ngoài lượng đã ghi nhận của lô.")
        self._gs25_clear_reservations(moves)
        self._gs25_check_available_stock(expected, self.location_dest_id, reservations=True)
        for move in moves:
            move.product_uom_qty = self._gs25_move_quantity(move, sum(qty for _qc, qty in expected[move.id]))
        self._gs25_stock_lines(expected, picked=True)
        for store in stores.sorted("id"):
            store._gs25_native_done()
        self._gs25_receiving_log("Đã xác nhận NVT/STOR cho lượng đạt theo lô.")
        return True

    def action_gs25_inventory_transfers(self):
        self.ensure_one()
        self.check_access("read")
        transfers = self.sudo().gs25_inventory_transfer_ids.with_user(self.env.uid)
        transfers.check_access("read")
        return {
            "type": "ir.actions.act_window", "name": "Chứng từ lưu kho và cách ly",
            "res_model": "stock.picking", "view_mode": "list,form", "domain": [("id", "in", transfers.ids)],
            "views": [(self.env.ref("gs25_receiving.view_receiving_dispatch_list").id, "list"),
                      (self.env.ref("gs25_receiving.view_receiving_picking_form").id, "form")],
        }


class StockMove(models.Model):
    _inherit = "stock.move"

    def write(self, vals):
        if vals.get("state") == "done":
            self.picking_id._gs25_check_inventory_gate()
        return super().write(vals)

    def _action_done(self, cancel_backorder=False):
        self.picking_id._gs25_check_inventory_gate()
        return super()._action_done(cancel_backorder=cancel_backorder)


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    gs25_receiving_quality_id = fields.Many2one(
        "gs25.receiving.quality.line", readonly=True, copy=False, index=True, ondelete="restrict", string="Dòng QC nguồn",
    )

    @api.model_create_multi
    def create(self, vals_list):
        defaults = self.default_get(["gs25_receiving_quality_id", "picking_id", "move_id", "state"])
        for original in vals_list:
            vals = dict(defaults, **original)
            move = self.env["stock.move"].sudo().browse(vals.get("move_id"))
            picking = move.picking_id or self.env["stock.picking"].sudo().browse(vals.get("picking_id"))
            if picking.id in _stock_execution.get():
                continue
            if (vals.get("gs25_receiving_quality_id") or picking.gs25_inventory_completed
                    or ((move.state == "done" or picking.state == "done" or vals.get("state") == "done")
                        and picking and picking._gs25_is_managed_stock())):
                raise AccessError("Không được thêm hoặc giả lập dòng đã ghi nhận theo QC.")
        return super().create(vals_list)

    def write(self, vals):
        if {"gs25_receiving_quality_id", "product_id", "product_uom_id", "quantity", "lot_id", "lot_name",
            "state", "move_id", "picking_id", "location_id", "location_dest_id", "owner_id", "package_id",
            "result_package_id"} & vals.keys():
            if "gs25_receiving_quality_id" in vals or self.filtered(
                lambda line: line.gs25_receiving_quality_id and line.state == "done"
                and line.picking_id.id not in _stock_execution.get()
            ):
                raise AccessError("Dòng kho đã ghi nhận theo QC được bảo toàn.")
        return super().write(vals)

    def unlink(self):
        if self.filtered(lambda line: line.gs25_receiving_quality_id and line.state == "done"
                         and line.picking_id.id not in _stock_execution.get()):
            raise AccessError("Không được xóa dòng kho đã ghi nhận theo QC.")
        return super().unlink()

    def _action_done(self):
        self.picking_id._gs25_check_inventory_gate()
        return super()._action_done()


class ReceivingQualityLine(models.Model):
    _inherit = "gs25.receiving.quality.line"

    gs25_sale_qty = fields.Float(readonly=True, digits="Product Unit", string="Đủ căn cứ nhập bán")
    gs25_quarantine_qty = fields.Float(readonly=True, digits="Product Unit", string="Đã chuyển tồn cách ly")
    gs25_unposted_qty = fields.Float(readonly=True, digits="Product Unit", string="Giữ vật lý, chưa ghi tồn")

    def _gs25_set_posted_quantities(self, sale, quarantine, unposted):
        # The RC-1 write whitelist blocks manual edits including RPC and import.
        return super(ReceivingQualityLine, self)._gs25_write_posted_stock({
            "gs25_sale_qty": sale, "gs25_quarantine_qty": quarantine, "gs25_unposted_qty": unposted,
        })


class ReceivingExceptionLine(models.Model):
    _inherit = "gs25.receiving.exception.line"

    isolation_picking_id = fields.Many2one(
        "stock.picking", readonly=True, copy=False, ondelete="restrict", string="Chứng từ điều chuyển cách ly",
    )
    posted_isolation_qty = fields.Float(readonly=True, digits="Product Unit", string="Lượng đã chuyển tồn cách ly")

    def _gs25_set_quarantine_posted(self, picking, quantity):
        return super(ReceivingExceptionLine, self)._gs25_write_posted_isolation({
            "isolation_picking_id": picking.id, "posted_isolation_qty": quantity,
            "stock_isolation_state": "done",
        })
