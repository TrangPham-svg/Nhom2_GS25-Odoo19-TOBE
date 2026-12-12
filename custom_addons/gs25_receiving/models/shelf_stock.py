from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import format_datetime, formatLang

from .receipt_stock import _lock_stock_records, _native_execution, _stock_execution
from .receiving_exception import ROLE
from .shelf_replenishment import _check_sellable_location, _lock_locations


def _configured_shelf_route(record):
    source, destination = record.location_id, record.location_dest_id
    if source.usage != "internal" or destination.usage != "internal":
        return False
    return bool(record.env["gs25.receiving.shelf.layout"].sudo().search_count([
        ("company_id", "=", record.company_id.id), ("storage_id", "=", source.id), ("shelf_id", "=", destination.id),
    ], limit=1))


def _shelf_unit_label(env, unit):
    if env.lang == "vi_VN" and unit == env.ref("uom.product_uom_unit"):
        return "Đơn vị"
    return unit.name


def _shelf_lot_label(env, lot, qty, unit):
    expiry = lot.expiration_date if lot else False
    return "%s · %s %s · HSD: %s" % (
        lot.name or "Không quản lý lô", formatLang(env, qty, dp="Product Unit"), _shelf_unit_label(env, unit),
        format_datetime(env, expiry) if expiry else "Chưa có HSD",
    )


class ReceivingShelfRule(models.Model):
    _inherit = "gs25.receiving.shelf.rule"

    def _gs25_check_shelf_operation_type(self):
        self.ensure_one()
        operation = self.warehouse_id.int_type_id
        if not operation.active or operation.code != "internal" or operation.company_id != self.company_id:
            raise ValidationError("Cần loại điều chuyển nội bộ đang hoạt động của NVT.")
        rule = self.env["stock.rule"]._get_push_rule(self.product_id, self.shelf_id, {
            "warehouse_id": self.warehouse_id, "route_ids": self.product_id.route_ids,
        })
        if rule:
            raise ValidationError("Kệ có quy tắc đẩy hàng. Cần kiểm tra cấu hình trước khi bổ sung.")
        return operation

    def _gs25_shelf_receipt_link(self, planned, receipt_id):
        if not isinstance(receipt_id, int) or not receipt_id or False in planned:
            return False
        picking = self.env["stock.picking"].with_user(self.env.uid).browse(receipt_id).exists()
        if not picking or not picking.has_access("read"):
            return False
        receipt = picking.sudo()
        if not receipt.gs25_inventory_completed or receipt.company_id != self.company_id:
            return False
        stores = receipt.gs25_inventory_transfer_ids.filtered(
            lambda p: p.state == "done" and p.gs25_inventory_destination == "store" and p.location_dest_id == self.storage_id
        )
        lines = stores.move_line_ids.filtered(lambda line: line.product_id == self.product_id)
        if all(self.product_id.uom_id.compare(sum(
            line.quantity_product_uom for line in lines if line.lot_id.id == lot_id
        ), amount) >= 0 for lot_id, amount in planned.items()):
            return receipt.id
        return False

    def _gs25_shelf_proposal(self, lock_lots=False):
        snapshot = self._gs25_shelf_snapshot(lock_lots=lock_lots)
        if not snapshot["transfer"]:
            raise ValidationError("Không có nhu cầu bổ sung hoặc không đủ tồn lưu trữ khả dụng.")
        return snapshot

    def _gs25_shelf_preview_values(self, snapshot, operation):
        return {
            "product_id": self.product_id.id,
            "base_uom_id": self.product_id.uom_id.id,
            "uom_id": self.uom_id.id,
            "storage_id": self.storage_id.id,
            "shelf_id": self.shelf_id.id,
            "operation_id": operation.id,
            "transfer": snapshot["transfer"],
            "lots": [[lot_id, qty] for lot_id, qty in snapshot["plan"].items()],
        }

    def action_gs25_preview_shelf(self):
        self.ensure_one()
        self._gs25_check_actor()
        rule = self.sudo().with_context({}, allowed_company_ids=[self.company_id.id])
        if not rule.active or not rule.layout_id.active:
            raise ValidationError("Định mức hoặc cấu hình kệ đã ngừng hoạt động.")
        rule.layout_id._gs25_check_layout()
        operation = rule._gs25_check_shelf_operation_type()
        snapshot = rule._gs25_shelf_proposal()
        receipt_id = self.env.context.get("gs25_shelf_source_receipt_id")
        wizard = self.env["gs25.receiving.shelf.preview"].sudo().with_context({}).create({
            "rule_id": rule.id,
            "product_id": rule.product_id.id,
            "uom_id": rule.uom_id.id,
            "storage_id": rule.storage_id.id,
            "shelf_id": rule.shelf_id.id,
            "transfer_qty": rule.product_id.uom_id._compute_quantity(snapshot["transfer"], rule.uom_id, round=False),
            "uom_label": _shelf_unit_label(self.env, rule.uom_id),
            "lot_preview": "\n".join(
                _shelf_lot_label(
                    self.env, rule.env["stock.lot"].browse(lot_id or []),
                    rule.product_id.uom_id._compute_quantity(qty, rule.uom_id, round=False), rule.uom_id,
                ) for lot_id, qty in snapshot["plan"].items()
            ),
            "preview_values": rule._gs25_shelf_preview_values(snapshot, operation),
            "receipt_id": receipt_id if isinstance(receipt_id, int) else False,
        })
        return {
            "type": "ir.actions.act_window", "name": "Lập phiếu bổ sung lên kệ",
            "res_model": wizard._name, "res_id": wizard.id, "view_mode": "form", "target": "new",
            "views": [(self.env.ref("gs25_receiving.view_shelf_preview_form").id, "form")],
        }

    def action_gs25_plan_shelf(self):
        self.ensure_one()
        return self._gs25_plan_shelf(self.env.context.get("gs25_shelf_source_receipt_id"))

    def _gs25_plan_shelf(self, receipt_id, preview_values=None):
        with self.env.cr.savepoint():
            rule = self._gs25_shelf_lock()
            operation = rule._gs25_check_shelf_operation_type()
            snapshot = rule._gs25_shelf_proposal(lock_lots=True)
            if preview_values is not None and preview_values != rule._gs25_shelf_preview_values(snapshot, operation):
                raise ValidationError("Số lượng, lô hoặc vị trí đề xuất đã thay đổi. Hãy đóng hộp thoại và xem lại đề xuất.")
            planned = snapshot["plan"]
            picking = rule.env["stock.picking"].create({
                "company_id": rule.company_id.id, "picking_type_id": operation.id, "origin": "GS25 - Bổ sung kệ",
                "location_id": rule.storage_id.id, "location_dest_id": rule.shelf_id.id,
            })
            picking._gs25_write_receipt({
                "gs25_shelf_rule_id": rule.id,
                "gs25_shelf_source_receipt_id": rule._gs25_shelf_receipt_link(planned, receipt_id),
                "gs25_shelf_plan": [{"lot_id": lot_id, "quantity": qty} for lot_id, qty in planned.items()],
                "gs25_shelf_created_by": self.env.uid,
            })
            with _native_execution(picking):
                move = rule.env["stock.move"].create({
                    "picking_id": picking.id, "company_id": rule.company_id.id, "product_id": rule.product_id.id,
                    "product_uom": rule.product_id.uom_id.id, "product_uom_qty": snapshot["transfer"],
                    "location_id": rule.storage_id.id, "location_dest_id": rule.shelf_id.id,
                })
                move._action_confirm(merge=False, create_proc=False)
                picking._gs25_clear_reservations(move)
                picking._gs25_prepare_shelf_lines(move, rule, planned, picked=False)
            rule.layout_id._gs25_touch()
            return picking._gs25_shelf_form_action()


class StockPicking(models.Model):
    _inherit = "stock.picking"

    gs25_store_location_id = fields.Many2one("stock.location", readonly=True, copy=False, ondelete="restrict",
                                            string="Đích lưu trữ đã ghi nhận")
    gs25_shelf_rule_id = fields.Many2one("gs25.receiving.shelf.rule", readonly=True, copy=False, index=True,
                                         ondelete="restrict", string="Định mức bổ sung kệ")
    gs25_shelf_source_receipt_id = fields.Many2one("stock.picking", readonly=True, copy=False, ondelete="restrict",
                                                   string="Phiếu nhập tham chiếu")
    gs25_shelf_created_by = fields.Many2one("res.users", readonly=True, copy=False, string="Người lập phiếu kệ")
    gs25_shelf_plan = fields.Json(readonly=True, copy=False)
    gs25_shelf_lots = fields.Text(compute="_compute_gs25_shelf_lots", string="Lô và lượng đã phân bổ")
    gs25_shelf_product_id = fields.Many2one(related="gs25_shelf_rule_id.product_id", string="Sản phẩm")
    gs25_shelf_total = fields.Float(compute="_compute_gs25_shelf_lots", string="Số lượng chuyển")
    gs25_shelf_uom_id = fields.Many2one(related="gs25_shelf_rule_id.uom_id", string="Đơn vị định mức")
    gs25_can_shelf_from_receipt = fields.Boolean(compute="_compute_gs25_can_shelf_from_receipt")

    def _gs25_receiving_protected_fields(self):
        return super()._gs25_receiving_protected_fields() | {
            "gs25_store_location_id", "gs25_shelf_rule_id", "gs25_shelf_source_receipt_id",
            "gs25_shelf_created_by", "gs25_shelf_plan",
        }

    def _gs25_is_managed_stock(self):
        self.ensure_one()
        return (bool(self.gs25_shelf_rule_id) or super()._gs25_is_managed_stock()
                or _configured_shelf_route(self))

    def action_cancel(self):
        if self.sudo().filtered(lambda p: p.gs25_shelf_rule_id and p.state not in ("done", "cancel")
                                and p.id not in _stock_execution.get()):
            raise AccessError("Hủy qua phiếu bổ sung lên kệ để kiểm tra phạm vi và cập nhật nhu cầu.")
        return super().action_cancel()

    def write(self, vals):
        managed_fields = {"location_id", "location_dest_id", "picking_type_id", "company_id", "move_ids", "move_line_ids"}
        if managed_fields & vals.keys() and self.sudo().filtered(
            lambda p: p.gs25_shelf_rule_id and p.id not in _stock_execution.get()
        ):
            raise AccessError("Không đổi vị trí hoặc dòng kho trên phiếu bổ sung lên kệ.")
        return super().write(vals)

    @api.depends("gs25_shelf_plan", "gs25_shelf_uom_id", "gs25_shelf_product_id.uom_id")
    @api.depends_context("lang", "tz")
    def _compute_gs25_shelf_lots(self):
        for picking in self:
            planned = picking.gs25_shelf_plan or []
            base = picking.gs25_shelf_product_id.uom_id
            unit = picking.gs25_shelf_uom_id
            lines = []
            total = 0.0
            for item in planned:
                lot = self.env["stock.lot"].sudo().browse(item["lot_id"])
                qty = base._compute_quantity(item["quantity"], unit, round=False)
                lines.append(_shelf_lot_label(self.env, lot, qty, unit))
                total += qty
            picking.gs25_shelf_lots = "\n".join(lines)
            picking.gs25_shelf_total = total

    @api.depends("gs25_inventory_completed", "gs25_inventory_transfer_ids.state")
    @api.depends_context("uid")
    def _compute_gs25_can_shelf_from_receipt(self):
        for picking in self:
            picking.gs25_can_shelf_from_receipt = (
                self.env.user.has_group(ROLE + "user") and picking.gs25_inventory_completed
                and bool(picking.sudo().gs25_inventory_transfer_ids.filtered(
                    lambda p: p.state == "done" and p.gs25_inventory_destination == "store"
                ))
            )

    def action_gs25_need_after_storage(self):
        self.ensure_one()
        self.check_access("read")
        if not self.gs25_can_shelf_from_receipt or self.company_id not in self.env.companies:
            raise AccessError("Chỉ mở kiểm tra kệ từ phiếu đã lưu kho đúng phạm vi.")
        stores = self.sudo().gs25_inventory_transfer_ids.filtered(
            lambda p: p.state == "done" and p.gs25_inventory_destination == "store"
        )
        rules = self.env["gs25.receiving.shelf.rule"].search([
            ("company_id", "=", self.company_id.id), ("product_id", "in", stores.move_ids.product_id.ids),
            ("layout_id.storage_id", "in", stores.location_dest_id.ids), ("layout_id.active", "=", True),
        ])
        action = rules._gs25_shelf_rule_action(rules.ids)
        action["context"] = {"gs25_shelf_source_receipt_id": self.id}
        return action

    def _gs25_store_destination(self, warehouse):
        return self.gs25_store_location_id or warehouse.lot_stock_id

    def _gs25_route_store_to_storage(self, warehouse, moves):
        layout = self.env["gs25.receiving.shelf.layout"]._gs25_for_warehouse(warehouse)
        if not layout or not moves:
            return
        layout._gs25_lock()
        if not layout.active:
            return
        _lock_locations(layout.storage_id | layout.shelf_id | warehouse.lot_stock_id)
        layout._gs25_check_layout()
        for product in moves.product_id:
            if self.env["stock.rule"]._get_push_rule(product, layout.storage_id, {
                "warehouse_id": warehouse, "route_ids": product.route_ids,
            }):
                raise ValidationError("Kho lưu trữ có quy tắc đẩy hàng. Cần kiểm tra trước khi chọn đích NVT/STOR.")
        moves.picking_id._gs25_write_receipt({
            "location_dest_id": layout.storage_id.id, "gs25_store_location_id": layout.storage_id.id,
        })
        moves.write({"location_dest_id": layout.storage_id.id})

    def _gs25_check_store_locations(self, warehouse, stores):
        locations = stores.gs25_store_location_id
        if locations:
            _lock_locations(locations | warehouse.lot_stock_id)
        for location in locations:
            _check_sellable_location(warehouse, location)
        for move in stores.filtered("gs25_store_location_id").move_ids.filtered(lambda ml: ml.state != "cancel"):
            if self.env["stock.rule"]._get_push_rule(move.product_id, move.location_dest_id, {
                "warehouse_id": warehouse, "route_ids": move.route_ids,
            }):
                raise ValidationError("Kho lưu trữ có quy tắc đẩy hàng. Cần kiểm tra đích NVT/STOR.")

    def _gs25_shelf_form_action(self):
        return {
            "type": "ir.actions.act_window", "name": "Phiếu bổ sung lên kệ",
            "res_model": "stock.picking", "view_mode": "form", "res_id": self.id,
            "views": [(self.env.ref("gs25_receiving.view_shelf_picking_form").id, "form")],
        }

    def _gs25_prepare_shelf_lines(self, move, rule, planned, picked):
        # Reuse the RC-3 exact-location quant locks, then reserve the selected lots using standard move lines.
        candidates, _reasons = rule._gs25_eligible_shelf_stock(lock_lots=True)
        by_lot = {}
        availability = {}
        for quant, free in candidates:
            key = quant.lot_id.id or False
            by_lot[key] = quant
            availability[key] = availability.get(key, 0.0) + free
        base = rule.product_id.uom_id
        if any(base.compare(availability.get(lot_id, 0.0), qty) < 0 for lot_id, qty in planned.items()):
            raise ValidationError("Lô dự kiến không còn đủ tồn khả dụng hoặc không đáp ứng HSD.")
        self._gs25_check_available_stock({move.id: [(by_lot[lot_id], qty) for lot_id, qty in planned.items()]},
                                         rule.storage_id, reservations=True)
        self.env["stock.move.line"].create([{
            "move_id": move.id, "picking_id": self.id, "company_id": rule.company_id.id,
            "product_id": rule.product_id.id, "product_uom_id": base.id,
            "location_id": rule.storage_id.id, "location_dest_id": rule.shelf_id.id,
            "lot_id": lot_id, "quantity": qty, "picked": picked,
        } for lot_id, qty in planned.items()])

    def _gs25_lock_shelf_picking(self, allow_inactive=False):
        self.ensure_one()
        self.check_access("read")
        rule = self.gs25_shelf_rule_id
        if not rule:
            raise AccessError("Phiếu không thuộc nghiệp vụ bổ sung kệ.")
        technical = rule._gs25_shelf_lock(allow_inactive=allow_inactive)
        picking = self._gs25_stock_environment()
        _lock_stock_records(picking)
        self.check_access("read")
        if picking.gs25_shelf_rule_id != technical or picking.state in ("done", "cancel"):
            raise ValidationError("Phiếu bổ sung kệ đã hoàn tất, đã hủy hoặc không còn hợp lệ.")
        return picking, technical

    def action_gs25_confirm_shelf(self):
        with self.env.cr.savepoint():
            picking, rule = self._gs25_lock_shelf_picking()
            operation = rule._gs25_check_shelf_operation_type()
            move = picking.move_ids
            _lock_stock_records(move)
            _lock_stock_records(move.move_line_ids)
            planned = {item["lot_id"]: item["quantity"] for item in picking.gs25_shelf_plan or []}
            base = rule.product_id.uom_id
            target = sum(planned.values())
            if (len(move) != 1 or not target or move.product_id != rule.product_id or move.product_uom != base
                    or base.compare(move.product_uom_qty, target) or picking.picking_type_id != operation
                    or picking.location_id != rule.storage_id or picking.location_dest_id != rule.shelf_id
                    or move.location_id != rule.storage_id or move.location_dest_id != rule.shelf_id):
                raise ValidationError("Sản phẩm, vị trí hoặc số lượng của phiếu đã thay đổi.")
            with _native_execution(picking):
                picking._gs25_clear_reservations(move)
                snapshot = rule._gs25_shelf_snapshot(exclude=picking, lock_lots=True)
                if base.compare(target, snapshot["need"]) > 0:
                    raise ValidationError("Nhu cầu hiện tại thấp hơn số lượng trên phiếu. Hủy và lập lại nếu cần.")
                picking._gs25_prepare_shelf_lines(move, rule, planned, picked=True)
                picking._gs25_native_done()
            rule.layout_id._gs25_touch()
            return True

    def action_gs25_cancel_shelf(self):
        with self.env.cr.savepoint():
            picking, rule = self._gs25_lock_shelf_picking(allow_inactive=True)
            with _native_execution(picking):
                picking.action_cancel()
            rule.layout_id._gs25_touch()
            return True


class StockMove(models.Model):
    _inherit = "stock.move"

    def write(self, vals):
        if {"picking_id", "product_id", "product_uom", "product_uom_qty", "location_id", "location_dest_id"} & vals.keys():
            if self.sudo().filtered(lambda m: m.picking_id.gs25_shelf_rule_id
                                    and m.picking_id.id not in _stock_execution.get()):
                raise AccessError("Không đổi dòng kho của phiếu bổ sung lên kệ.")
        return super().write(vals)

    def _action_done(self, cancel_backorder=False):
        if self.sudo().filtered(lambda move: not move.picking_id and move.state not in ("done", "cancel")
                                and _configured_shelf_route(move)):
            raise ValidationError("Tuyến kho lưu trữ → kệ phải dùng phiếu bổ sung lên kệ đã được kiểm tra.")
        return super()._action_done(cancel_backorder=cancel_backorder)


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    def _gs25_shelf_locked(self):
        return self.sudo().filtered(lambda line: line.picking_id.gs25_shelf_rule_id
                                    and line.picking_id.id not in _stock_execution.get())

    @api.model_create_multi
    def create(self, vals_list):
        defaults = self.default_get(["picking_id", "move_id"])
        for vals in vals_list:
            mv = self.env["stock.move"].sudo().browse(vals.get("move_id", defaults.get("move_id")))
            picking = mv.picking_id or self.env["stock.picking"].sudo().browse(vals.get("picking_id", defaults.get("picking_id")))
            if picking.gs25_shelf_rule_id and picking.state == "done" and picking.id not in _stock_execution.get():
                raise AccessError("Không thêm dòng kho vào phiếu kệ đã hoàn tất.")
        return super().create(vals_list)

    def write(self, vals):
        protected = {"quantity", "lot_id", "lot_name", "product_uom_id", "product_id", "location_id", "location_dest_id",
                     "picking_id", "move_id", "owner_id", "package_id", "result_package_id"}
        if protected & vals.keys() and self._gs25_shelf_locked().filtered(
            lambda line: line.state == "done" or {"picking_id", "move_id"} & vals.keys()
        ):
            raise AccessError("Không sửa dòng kho đã hoàn tất hoặc chuyển dòng khỏi phiếu bổ sung lên kệ.")
        return super().write(vals)

    def unlink(self):
        if self._gs25_shelf_locked().filtered(lambda line: line.state == "done"):
            raise AccessError("Giữ dòng kho của phiếu bổ sung lên kệ đã hoàn tất.")
        return super().unlink()
