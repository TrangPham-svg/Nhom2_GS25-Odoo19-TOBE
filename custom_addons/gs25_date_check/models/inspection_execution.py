from collections import defaultdict
from contextvars import ContextVar

from markupsafe import Markup
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, ValidationError

from .weekly_inspection import USER, check_quantity


_create_for = ContextVar("gs25_dc_stock_create_for", default=False)
_post_picking = ContextVar("gs25_dc_post_picking", default=False)
_post_scrap = ContextVar("gs25_dc_post_scrap", default=False)

QUARANTINE = [("rejected", "Hàng không đạt"), ("verify", "Hàng chờ xác minh")]


class DateCheckExecution(models.Model):
    _inherit = "gs25.date.check.record"

    quarantine_kind = fields.Selection(QUARANTINE, readonly=True, copy=False, string="Nhóm cách ly")
    quarantine_reported_at = fields.Datetime(readonly=True, copy=False, string="Báo cách ly lúc")
    quarantine_reported_by_id = fields.Many2one("res.users", readonly=True, copy=False, string="Người cách ly vật lý")
    quarantine_picking_ids = fields.One2many("stock.picking", "gs25_date_check_id", readonly=True, copy=False,
                                            groups="stock.group_stock_user", string="Điều chuyển DC")
    quarantine_posted_qty = fields.Float(compute="_compute_execution_totals", string="Đã ghi tồn cách ly")
    quarantine_physical_qty = fields.Float(compute="_compute_execution_totals", string="Đã cách ly vật lý")
    quarantine_unposted_qty = fields.Float(compute="_compute_execution_totals", string="Cách ly chưa ghi sổ")
    released_qty = fields.Float(readonly=True, copy=False, string="Đã giải phóng")
    physically_processed_qty = fields.Float(readonly=True, copy=False, string="Đã thực hiện thực tế")
    execution_reported_by_id = fields.Many2one("res.users", readonly=True, copy=False, string="Người báo thực hiện")
    execution_reported_at = fields.Datetime(readonly=True, copy=False, string="Báo thực hiện lúc")
    execution_report_note = fields.Text(readonly=True, copy=False, string="Kết quả thực hiện")
    confirmed_by_id = fields.Many2one("res.users", readonly=True, copy=False, string="Người xác nhận kết quả")
    confirmed_at = fields.Datetime(readonly=True, copy=False, string="Xác nhận kết quả lúc")
    inventory_posted_qty = fields.Float(readonly=True, copy=False, string="Số lượng đã ghi sổ xử lý")
    remaining_action_qty = fields.Float(compute="_compute_execution_totals", string="Còn phải xử lý")
    reconciled_at = fields.Datetime(readonly=True, copy=False, string="Đối soát lúc")
    reconciled_by_id = fields.Many2one("res.users", readonly=True, copy=False, string="Người xác nhận đối soát")
    reconciliation_note = fields.Text(readonly=True, copy=False, string="Căn cứ đối soát")
    reconciliation_move_ids = fields.Many2many(
        "stock.move", "gs25_dc_reconciliation_move_rel", "record_id", "move_id", readonly=True,
        copy=False, groups="stock.group_stock_user", string="Điều chỉnh tồn đã đối soát",
    )

    @api.depends("inspection_line_ids.hold_report_qty", "inspection_line_ids.hold_post_qty",
                 "decision_quantity", "processed_quantity")
    def _compute_execution_totals(self):
        for record in self:
            lines = record.inspection_line_ids
            record.quarantine_physical_qty = sum(lines.mapped("hold_report_qty"))
            record.quarantine_posted_qty = sum(lines.mapped("hold_post_qty"))
            record.quarantine_unposted_qty = max(0, record.quarantine_physical_qty - record.quarantine_posted_qty)
            record.remaining_action_qty = max(0, record.decision_quantity - record.processed_quantity)

    def _gs25_protected_fields(self):
        return super()._gs25_protected_fields() | {
            "quarantine_kind", "quarantine_reported_at", "quarantine_reported_by_id", "quarantine_picking_ids",
            "released_qty", "physically_processed_qty", "execution_reported_by_id", "execution_reported_at",
            "execution_report_note", "confirmed_by_id", "confirmed_at", "inventory_posted_qty",
            "reconciled_at", "reconciled_by_id", "reconciliation_note", "reconciliation_move_ids",
        }

    def _gs25_has_quarantine(self):
        self.ensure_one()
        return bool(self.quarantine_reported_at)

    def unlink(self):
        self._gs25_lock_records("unlink")
        if any(record._gs25_has_quarantine() for record in self):
            raise ValidationError("Phiếu có nghĩa vụ cách ly phải được giữ để truy xuất.")
        return super().unlink()

    def _gs25_can_cancel(self):
        return not self.execution_reported_at and super()._gs25_can_cancel()

    def _gs25_staff_operation(self, states):
        self.ensure_one()
        self._gs25_lock_records()
        if (self.create_uid != self.env.user or not self.env.user.has_group(USER)
                or self._gs25_is_warehouse_actor(self.env.user)):
            raise AccessError("Chỉ nhân viên phụ trách phiếu tại NVT được thực hiện.")
        if not self.inspection_required or self.state not in states:
            raise ValidationError("Phiếu không còn ở mốc cho phép thực hiện thao tác.")

    def action_gs25_open_execution(self):
        self.ensure_one()
        self.check_access("read")
        return self._gs25_execution_dialog("report", "Báo cáo kết quả thực hiện")

    def action_gs25_open_quarantine(self):
        self.ensure_one()
        self.check_access("read")
        return self._gs25_execution_dialog("quarantine", "Xác nhận cách ly vật lý")

    def action_gs25_open_reconciliation(self):
        self._gs25_lock_for_manager()
        return self._gs25_execution_dialog("reconcile", "Xác nhận đối soát tồn kho")

    def action_gs25_open_release(self):
        self._gs25_lock_for_manager()
        return self._gs25_execution_dialog("release", "Giải phóng hàng chờ xác minh")

    def _gs25_execution_dialog(self, operation, name):
        return {"type": "ir.actions.act_window", "name": name, "res_model": "gs25.date.check.execution",
                "view_mode": "form", "target": "new", "context": {
                    "default_record_id": self.id, "default_operation": operation,
                    "default_revision": self.inspection_revision,
                    "default_quantity": self.decision_quantity if operation == "report" else 0,
                }}

    def _gs25_revision_matches(self, revision):
        if self.inspection_revision != revision:
            raise ValidationError("Phiên bản đã thay đổi. Mở lại thao tác trên phiếu.")

    def _gs25_report_quarantine(self, kind, reason, revision):
        self._gs25_staff_operation(("draft", "waiting", "approved"))
        self._gs25_revision_matches(revision)
        if self.inspection_status in ("new", "pending") or self.quarantine_reported_at:
            raise ValidationError("Cần kiểm đếm toàn bộ lô trước khi ghi cách ly; phiếu chỉ ghi một lần.")
        if kind not in dict(QUARANTINE) or not (reason or "").strip():
            raise ValidationError("Chọn nhóm cách ly và ghi rõ lý do.")
        if self.expiry_status == "expired" and kind != "rejected":
            raise ValidationError("Hàng hết hạn phải tách vào nhóm hàng không đạt.")
        self._gs25_lock_lot()
        others = self.sudo().search([
            ("company_id", "=", self.company_id.id), ("lot_id", "=", self.lot_id.id),
            ("id", "!=", self.id), "|", ("quarantine_reported_at", "!=", False),
            "&", ("state", "=", "approved"), ("handling_action", "=", "remove"),
        ])
        if any(other.quarantine_physical_qty > other.inventory_posted_qty + other.released_qty
               or other.state == "approved" and other.handling_action == "remove" for other in others):
            raise ValidationError("Cùng lô đang có nghĩa vụ cách ly ở một phiếu DC khác.")
        unit = self.product_id.uom_id
        lines = self.current_inspection_line_ids.filtered("hold_input_qty")
        if not lines or any(unit.compare(line.hold_input_qty, line.counted_qty) > 0 for line in lines):
            raise ValidationError("Nhập lượng cách ly dương, không vượt thực đếm ở mỗi vị trí.")
        for line in lines:
            line._gs25_write_hold({"hold_report_qty": line.hold_input_qty})
        self._gs25_workflow_write({
            "quarantine_kind": kind, "quarantine_reported_at": fields.Datetime.now(),
            "quarantine_reported_by_id": self.env.uid,
        })
        self.message_post(body=Markup("<p>Đã cách ly vật lý %s %s. %s</p>") % (
            sum(lines.mapped("hold_report_qty")), unit.name, reason,
        ), subtype_xmlid="mail.mt_note")
        self._gs25_notify_work("Cần xác nhận ghi tồn cách ly", managers=True)

    def _gs25_lock_inventory_operation(self):
        self._gs25_lock_for_manager()
        if not self.env.user.has_group("stock.group_stock_user"):
            raise AccessError("Cần quyền Inventory hiện có để xác nhận chứng từ kho.")
        self._gs25_lock_lot()

    def _gs25_lock_for_manager(self):
        res = super()._gs25_lock_for_manager()
        if self.inspection_required and self._gs25_is_warehouse_actor(self.env.user):
            raise AccessError("Chỉ quản lý Date Check tại NVT được thao tác.")
        return res

    def _gs25_lock_lot(self):
        self.lot_id.flush_recordset()
        self.env.cr.execute("SELECT id FROM stock_lot WHERE id = %s FOR UPDATE", (self.lot_id.id,))
        self.lot_id.invalidate_recordset()

    def _gs25_quarantine_configuration(self):
        if "gs25.receiving.quarantine.config" not in self.env:
            raise ValidationError("Cần cấu hình cách ly dùng chung của GS25 Receiving.")
        config = self.env["gs25.receiving.quarantine.config"].sudo().search([
            ("company_id", "=", self.company_id.id),
        ], limit=1)
        if not config:
            raise ValidationError("Chưa cấu hình vị trí cách ly chung tại NVT.")
        warehouse = self.company_id.sudo()._gs25_get_store_warehouse()
        root = config.root_id
        targets = config.rejected_id | config.verification_id
        if (not warehouse or len(targets) != 2 or not warehouse.int_type_id.active
                or any(not target.active or target.usage != "internal" or target.company_id != self.company_id
                       or root.id not in {int(node) for node in target.parent_path.split("/") if node}
                       for target in targets)
                or warehouse.lot_stock_id.id in {int(node) for node in root.parent_path.split("/") if node}):
            raise ValidationError("Cấu hình cách ly phải thuộc NVT và tách khỏi cây tồn bán.")
        return warehouse, config

    def _gs25_locked_quant_buckets(self, locations):
        quants = self.env["stock.quant"].search([
            ("company_id", "=", self.company_id.id), ("location_id", "in", locations.ids),
            ("lot_id", "=", self.lot_id.id), ("product_id", "=", self.product_id.id),
            ("owner_id", "=", False), ("package_id", "=", False),
        ])
        if quants:
            quants.flush_recordset()
            self.env.cr.execute("SELECT id FROM stock_quant WHERE id IN %s ORDER BY id FOR UPDATE", (tuple(quants.ids),))
            quants.invalidate_recordset()
        return quants

    def _gs25_free_quantity(self, quants):
        return max(0, self.product_id.uom_id.round(
            sum(quant.quantity - quant.reserved_quantity for quant in quants), rounding_method="DOWN",
        ))

    def _gs25_native_internal(self, warehouse, source, target, qty, purpose):
        unit = self.product_id.uom_id
        if self.env["stock.rule"]._get_push_rule(self.product_id, target, {
            "warehouse_id": warehouse, "route_ids": self.product_id.route_ids,
        }):
            raise ValidationError("Vị trí đích có quy tắc đẩy hàng. Kiểm tra tuyến trước khi điều chuyển DC.")
        token = _create_for.set(self.id)
        try:
            transfer = self.env["stock.picking"].create({
                "picking_type_id": warehouse.int_type_id.id, "company_id": self.company_id.id,
                "location_id": source.id, "location_dest_id": target.id, "origin": self.display_name,
                "gs25_date_check_id": self.id, "gs25_date_check_stock_kind": purpose,
                "move_ids": [Command.create({
                    "product_id": self.product_id.id, "product_uom": unit.id, "product_uom_qty": qty,
                    "location_id": source.id, "location_dest_id": target.id,
                })],
            })
        finally:
            _create_for.reset(token)
        token = _post_picking.set(transfer.id)
        try:
            transfer.action_confirm()
            move = transfer.move_ids
            move._do_unreserve()
            allocation = [(source.id, self.lot_id.id, qty)]
            warehouse._gs25_reserve_qualified_move(move, allocation)
            warehouse._gs25_check_qualified_move_plan(move, allocation)
            move.picked = True
            transfer.with_context(skip_backorder=True, skip_sms=True, skip_expired=True).button_validate()
            if transfer.state != "done":
                raise ValidationError("Điều chuyển Date Check chưa hoàn tất.")
            warehouse._gs25_check_qualified_move_plan(move, allocation)
        finally:
            _post_picking.reset(token)
        return transfer

    def _gs25_own_quarantine_balance(self, quants, target):
        total = self.quarantine_posted_qty - self.inventory_posted_qty - self.released_qty
        on_hand = sum(quants.filtered(lambda row: row.location_id == target).mapped("quantity"))
        if self.product_id.uom_id.compare(total, on_hand):
            raise ValidationError("Tồn cùng lô tại vị trí cách ly có nguồn khác hoặc đã đổi. Cần đối chiếu trước.")
        return total

    def action_gs25_post_quarantine(self):
        self._gs25_lock_inventory_operation()
        if (self.state not in ("waiting", "approved", "cancelled") or not self.quarantine_reported_at
                or self.quarantine_unposted_qty <= 0 or self.inventory_posted_qty or self.released_qty):
            raise ValidationError("Phiếu không còn lượng có thể ghi nhận cách ly.")
        warehouse, config = self._gs25_quarantine_configuration()
        target = config.rejected_id if self.quarantine_kind == "rejected" else config.verification_id
        target = target.with_env(self.env)
        lines = self.current_inspection_line_ids.filtered(
            lambda line: line.hold_report_qty > line.hold_post_qty
        )
        sales = self._gs25_sales_locations()
        quants = self._gs25_locked_quant_buckets(lines.location_id | target)
        self._gs25_own_quarantine_balance(quants, target)
        if self.env["stock.quant"].search_count([
            ("company_id", "=", self.company_id.id), ("location_id", "=", target.id),
            ("lot_id", "=", self.lot_id.id), ("quantity", "!=", 0), "|",
            ("owner_id", "!=", False), ("package_id", "!=", False),
        ]):
            raise ValidationError("Vị trí cách ly có cùng lô kèm chủ sở hữu hoặc kiện khác.")
        others = self.sudo().search([
            ("company_id", "=", self.company_id.id), ("lot_id", "=", self.lot_id.id),
            ("id", "!=", self.id), ("quarantine_reported_at", "!=", False),
        ])
        if any(other.quarantine_unposted_qty for other in others):
            raise ValidationError("Một phiếu DC khác đang giữ lượng chưa ghi sổ của cùng lô.")
        posted = False
        for line in lines.filtered(lambda row: row.location_id in sales):
            position = line.location_id
            if self.env["stock.scrap"].search_count([
                ("company_id", "=", self.company_id.id), ("state", "=", "draft"),
                ("lot_id", "=", self.lot_id.id), ("location_id", "=", position.id),
            ]):
                continue
            free = self._gs25_free_quantity(quants.filtered(lambda quant: quant.location_id == position))
            qty = min(free, line.hold_report_qty - line.hold_post_qty)
            if self.product_id.uom_id.compare(qty, 0) > 0:
                self._gs25_native_internal(warehouse, position, target, qty, "quarantine")
                line._gs25_write_hold({"hold_post_qty": line.hold_post_qty + qty})
                posted = True
        if not posted:
            raise ValidationError("Chưa xác định được tồn khả dụng để ghi cách ly. Giữ nguyên ghi nhận vật lý.")

    def _gs25_accept_reconciliation(self, moves, reason, revision):
        self._gs25_lock_inventory_operation()
        self._gs25_revision_matches(revision)
        if self.inspection_status != "difference" or self.reconciled_at or not (reason or "").strip():
            raise ValidationError("Cần sai lệch chưa đối soát và lý do xác nhận.")
        moves.check_access("read")
        lines = self.current_inspection_line_ids
        expected = {line.location_id.id: line.difference_qty for line in lines if line.is_difference}
        actual = defaultdict(float)
        for move in moves:
            if (move.state != "done" or move.company_id != self.company_id or move.product_id != self.product_id
                    or move.date < min(lines.mapped("snapshot_at")) or move.scrap_id
                    or move.picking_id.gs25_date_check_id):
                raise ValidationError("Chứng từ phải hoàn tất, đúng lô, công ty và phát sinh sau snapshot.")
            for row in move.move_line_ids:
                if (row.lot_id != self.lot_id or any(
                        loc.id not in lines.location_id.ids and loc.usage != "inventory"
                        for loc in (row.location_id | row.location_dest_id))):
                    raise ValidationError("Dòng kho phải đúng lô và vị trí tồn bán NVT hoặc vị trí kiểm kê.")
                if row.location_id in lines.location_id:
                    actual[row.location_id.id] -= row.quantity_product_uom
                if row.location_dest_id in lines.location_id:
                    actual[row.location_dest_id.id] += row.quantity_product_uom
        unit = self.product_id.uom_id
        if any(unit.compare(actual[key], expected.get(key, 0)) for key in set(actual) | set(expected)):
            raise ValidationError("Số lượng trên chứng từ không khớp chênh lệch theo từng vị trí.")
        if self.sudo().search_count([("reconciliation_move_ids", "in", moves.ids)], limit=1):
            raise ValidationError("Chứng từ đã được một phiếu khác dùng để đối soát.")
        self._gs25_workflow_write({
            "reconciled_at": fields.Datetime.now(), "reconciled_by_id": self.env.uid,
            "reconciliation_note": reason, "reconciliation_move_ids": [Command.set(moves.ids)],
        })

    def _gs25_release_quarantine(self, reason, revision):
        self._gs25_lock_inventory_operation()
        self._gs25_revision_matches(revision)
        if (self.quarantine_kind != "verify" or self.handling_action == "remove" or self.expiry_status not in ("normal", "near_expiry")
                or self.quality_result != "good" or self.quarantine_unposted_qty or self.released_qty
                or self.inspection_status == "difference" and not self.reconciled_at or not (reason or "").strip()):
            raise ValidationError("Cần xác minh hàng đạt, còn hạn và đối soát đủ trước khi giải phóng.")
        warehouse, config = self._gs25_quarantine_configuration()
        source = config.verification_id.with_env(self.env)
        quants = self._gs25_locked_quant_buckets(source)
        qty = self._gs25_own_quarantine_balance(quants, source)
        if qty <= 0 or self.product_id.uom_id.compare(self._gs25_free_quantity(quants), qty) < 0:
            raise ValidationError("Không đủ tồn cách ly khả dụng của phiếu.")
        self._gs25_native_internal(warehouse, source, warehouse.lot_stock_id.with_env(self.env), qty, "release")
        self._gs25_workflow_write({"released_qty": qty})
        self.message_post(body=Markup("<p>Đã giải phóng tồn DC. %s</p>") % reason, subtype_xmlid="mail.mt_note")

    def _gs25_report_execution(self, qty, note, revision):
        self._gs25_staff_operation(("approved",))
        self._gs25_revision_matches(revision)
        self._gs25_validate_final_action(self.decision_action, self.decision_review_at)
        unit = self.product_id.uom_id
        check_quantity(qty, unit)
        if unit.compare(qty, self.decision_quantity) > 0 or not (note or "").strip():
            raise ValidationError("Ghi kết quả thực tế và không vượt lượng đã duyệt.")
        if self.decision_action == "remove" and unit.compare(qty, self.quarantine_physical_qty) > 0:
            raise ValidationError("Lượng loại bỏ thực tế vượt lượng đã cách ly vật lý.")
        if self.execution_reported_at and unit.compare(qty, self.physically_processed_qty) < 0:
            raise ValidationError("Lượng thực hiện lũy kế không được giảm.")
        if self.execution_reported_at and unit.compare(qty, self.physically_processed_qty) == 0:
            raise ValidationError("Lượng thực hiện này đã được báo cáo.")
        self._gs25_workflow_write({
            "physically_processed_qty": qty, "execution_reported_by_id": self.env.uid,
            "execution_reported_at": fields.Datetime.now(), "execution_report_note": note,
        })
        self.message_post(body=Markup("<p>Đã báo thực hiện %s %s. %s</p>") % (qty, unit.name, note),
                          subtype_xmlid="mail.mt_note")
        self._gs25_notify_work("Có kết quả thực hiện chờ xác nhận", managers=True)

    def _gs25_confirm_removal(self):
        self._gs25_lock_inventory_operation()
        _warehouse, config = self._gs25_quarantine_configuration()
        source = (config.rejected_id if self.quarantine_kind == "rejected" else config.verification_id).with_env(self.env)
        quants = self._gs25_locked_quant_buckets(source)
        due = self.decision_quantity
        unit = self.product_id.uom_id
        if (unit.compare(self._gs25_own_quarantine_balance(quants, source), due)
                or unit.compare(self._gs25_free_quantity(quants), due) < 0):
            raise ValidationError("Cần đúng lượng cách ly có căn cứ và đủ tồn khả dụng để xác nhận Scrap.")
        token = _create_for.set(self.id)
        try:
            scrap = self.env["stock.scrap"].create({
                "company_id": self.company_id.id, "product_id": self.product_id.id, "product_uom_id": unit.id,
                "lot_id": self.lot_id.id, "location_id": source.id, "scrap_qty": due,
                "origin": self.name, "gs25_date_check_id": self.id,
            })
        finally:
            _create_for.reset(token)
        token = _post_scrap.set(scrap.id)
        try:
            scrap.action_validate()
            if scrap.state != "done":
                raise ValidationError("Chứng từ Scrap chưa hoàn tất.")
        finally:
            _post_scrap.reset(token)
        return scrap

    def action_gs25_confirm_execution(self):
        self._gs25_lock_for_manager()
        unit = self.product_id.uom_id
        if (self.state != "approved" or not self.decision_action or not self.execution_reported_at
                or unit.compare(self.physically_processed_qty, self.decision_quantity)
                or self.quarantine_unposted_qty or self._gs25_has_scrap()
                or self.inspection_status == "difference" and not self.reconciled_at):
            raise ValidationError("Phiếu còn chênh lệch, còn lượng cách ly hoặc chưa báo đủ lượng đã duyệt.")
        self._gs25_validate_final_action(self.decision_action, self.decision_review_at)
        action, qty = self.decision_action, self.decision_quantity
        now = fields.Datetime.now()
        lot = self.lot_id.with_company(self.company_id)
        lot_values = {"gs25_priority_quantity": 0, "gs25_monitor_quantity": 0, "gs25_next_check_date": False,
                      "gs25_last_handling_date": now, "gs25_last_handling_user_id": self.env.uid,
                      "gs25_monitor_owner_id": False, "gs25_monitor_completed_at": False}
        values = {"state": "done", "processed_quantity": qty, "processed_by_id": self.execution_reported_by_id.id,
                  "processed_date": now, "confirmed_at": now, "confirmed_by_id": self.env.uid,
                  "processing_note": self.execution_report_note}
        if action == "remove":
            scrap = self._gs25_confirm_removal()
            values.update(inventory_posted_qty=qty, scrap_ids=[Command.link(scrap.id)])
            lot_values["gs25_handling_status"] = "removed"
        else:
            self._gs25_lock_lot()
            self._gs25_validate_final_action(action, self.decision_review_at)
            if (unit.compare(lot.gs25_nvt_quantity, qty) < 0
                    or unit.compare(self.quarantine_posted_qty, self.released_qty) > 0):
                raise ValidationError("Không đủ tồn bán hoặc phiếu còn hàng cách ly chưa giải phóng.")
            if action == "priority_sale":
                lot_values.update(gs25_handling_status=action, gs25_priority_quantity=qty)
            else:
                values["next_check_date"] = self.decision_review_at
                lot_values.update(gs25_handling_status=action, gs25_monitor_quantity=qty,
                                  gs25_next_check_date=self.decision_review_at, gs25_monitor_owner_id=self.create_uid.id)
        lot.sudo()._gs25_update_handling(lot_values)
        self._gs25_workflow_write(values)
        self._gs25_notify_work("Đã xác nhận kết quả xử lý")

    def _gs25_position_commitments(self):
        """Outstanding DC quantities still attributable to sale locations, in inventory UoM."""
        commitments = defaultdict(float)
        for record in self.filtered("inspection_required"):
            removal = record.decision_quantity if record.state == "approved" and record.decision_action == "remove" else 0
            lines = record.current_inspection_line_ids.sorted("location_id")
            extra = max(0, removal - sum(lines.mapped("hold_report_qty")))
            for line in lines:
                waiting = max(0, line.hold_report_qty - line.hold_post_qty)
                additional = min(extra, max(0, line.counted_qty - line.hold_report_qty))
                extra -= additional
                commitments[(line.location_id.id, record.lot_id.id)] += waiting + additional
        return commitments

    def action_open_process_wizard(self):
        if self.inspection_required:
            raise ValidationError("Dùng Báo cáo thực hiện và Xác nhận kết quả trên phiếu mới.")
        return super().action_open_process_wizard()

    def _gs25_process(self, note=False, next_check_date=False):
        if self.inspection_required:
            raise ValidationError("Dùng Báo cáo thực hiện và Xác nhận kết quả trên phiếu mới.")
        return super()._gs25_process(note=note, next_check_date=next_check_date)


class DateCheckInspectionHold(models.Model):
    _inherit = "gs25.date.check.inspection.line"

    hold_input_qty = fields.Float(string="Lượng tách vật lý")
    hold_report_qty = fields.Float(readonly=True, string="Đã báo cách ly")
    hold_post_qty = fields.Float(readonly=True, string="Đã ghi tồn cách ly")
    hold_editable = fields.Boolean(compute="_compute_hold_editable")

    @api.depends("counted", "revision", "record_id.inspection_revision", "record_id.state",
                 "record_id.create_uid", "record_id.quarantine_reported_at")
    @api.depends_context("uid")
    def _compute_hold_editable(self):
        for line in self:
            record = line.record_id
            line.hold_editable = (line.counted and line.revision == record.inspection_revision and not record.quarantine_reported_at
                                  and record.create_uid == self.env.user and record.state in ("draft", "waiting", "approved"))

    def write(self, vals):
        if "hold_input_qty" not in vals:
            return super().write(vals)
        if set(vals) != {"hold_input_qty"}:
            raise AccessError("Lưu kết quả kiểm đếm trước khi nhập lượng cách ly vật lý.")
        self.check_access("write")
        self.record_id._gs25_lock_records()
        self.invalidate_recordset()
        for line in self:
            if not line.hold_editable:
                raise AccessError("Chỉ ghi lượng cách ly cho dòng đã đếm và chưa báo cách ly.")
            unit = line.record_id.product_id.uom_id
            check_quantity(vals["hold_input_qty"], unit)
            if unit.compare(vals["hold_input_qty"], line.counted_qty) > 0:
                raise ValidationError("Không ghi quá lượng hàng thực đếm ở vị trí.")
        return self._gs25_write_hold(vals)

    def _gs25_write_hold(self, vals):
        # Kept on the count model so only the checked business entry points bypass snapshot field protection.
        return self._gs25_write_snapshot_fields(vals)


class DateCheckExecutionWizard(models.TransientModel):
    _name = "gs25.date.check.execution"
    _description = "Ghi nhận cách ly và thực hiện Date Check"

    record_id = fields.Many2one("gs25.date.check.record", required=True, readonly=True)
    operation = fields.Selection([
        ("quarantine", "Cách ly vật lý"), ("report", "Báo cáo thực hiện"), ("reconcile", "Đối soát tồn"),
        ("release", "Giải phóng cách ly"),
    ], required=True, readonly=True)
    revision = fields.Integer(readonly=True)
    kind = fields.Selection(QUARANTINE, string="Nhóm cách ly")
    quantity = fields.Float(string="Lượng thực hiện lũy kế")
    note = fields.Text(required=True, string="Nội dung và căn cứ")
    move_ids = fields.Many2many("stock.move", string="Dòng điều chuyển/kiểm kê đã hoàn tất",
                               groups="stock.group_stock_user")

    def action_confirm(self):
        self.ensure_one()
        if self.operation == "quarantine":
            self.record_id._gs25_report_quarantine(self.kind, self.note, self.revision)
        elif self.operation == "report":
            self.record_id._gs25_report_execution(self.quantity, self.note, self.revision)
        elif self.operation == "reconcile":
            self.record_id._gs25_accept_reconciliation(self.move_ids, self.note, self.revision)
        else:
            self.record_id._gs25_release_quarantine(self.note, self.revision)
        return {"type": "ir.actions.act_window_close"}


class DateCheckPicking(models.Model):
    _inherit = "stock.picking"

    def _gs25_dc_native_creation(self):
        return bool(_create_for.get())

    gs25_date_check_id = fields.Many2one("gs25.date.check.record", readonly=True, copy=False, index=True,
                                        ondelete="restrict", check_company=True, string="Phiếu Date Check")
    gs25_date_check_stock_kind = fields.Selection([("quarantine", "Cách ly DC"), ("release", "Giải phóng DC")],
                                                  readonly=True, copy=False, string="Nghiệp vụ Date Check")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            record = vals.get("gs25_date_check_id", self.env.context.get("default_gs25_date_check_id"))
            kind = vals.get("gs25_date_check_stock_kind", self.env.context.get("default_gs25_date_check_stock_kind"))
            if (record or kind) and (not record or record != _create_for.get()):
                raise AccessError("Chứng từ DC chỉ được tạo từ phiếu nghiệp vụ.")
        return super().create(vals_list)

    def write(self, vals):
        if {"gs25_date_check_id", "gs25_date_check_stock_kind"}.intersection(vals):
            raise AccessError("Không được thay đổi nguồn Date Check của chứng từ.")
        if {"move_ids", "move_line_ids", "state", "location_id", "location_dest_id"}.intersection(vals):
            self._gs25_check_dc_edit()
        return super().write(vals)

    def _gs25_dc_native_allowed(self):
        return bool(self and (self.sudo().gs25_date_check_id and self.id == _post_picking.get()))

    def _gs25_check_dc_edit(self):
        if any(p.sudo().gs25_date_check_id and not p._gs25_dc_native_allowed() for p in self):
            raise AccessError("Chứng từ kho của Date Check chỉ được ghi nhận qua phiếu nghiệp vụ.")

    def _action_done(self):
        self._gs25_check_dc_edit()
        return super()._action_done()

    def unlink(self):
        self._gs25_check_dc_edit()
        return super().unlink()


class DateCheckScrap(models.Model):
    _inherit = "stock.scrap"

    gs25_date_check_id = fields.Many2one("gs25.date.check.record", readonly=True, copy=False, index=True,
                                        ondelete="restrict", check_company=True, string="Phiếu Date Check")

    @api.model_create_multi
    def create(self, vals_list):
        if any((key := vals.get("gs25_date_check_id", self.env.context.get("default_gs25_date_check_id")))
               and key != _create_for.get() for vals in vals_list):
            raise AccessError("Chỉ tạo Scrap DC từ phiếu xử lý đã duyệt.")
        return super().create(vals_list)

    def _gs25_dc_native_allowed(self):
        return bool(self and self.id == _post_scrap.get())

    def _gs25_validate_legacy_dc_scrap(self):
        self.ensure_one()
        token = _post_scrap.set(self.id)
        try:
            return self.action_validate()
        finally:
            _post_scrap.reset(token)

    def write(self, vals):
        if "gs25_date_check_id" in vals or any(
            scrap.sudo().gs25_date_check_id and not scrap._gs25_dc_native_allowed() for scrap in self
        ):
            raise AccessError("Không thay đổi chứng từ Scrap đã ghi cho Date Check.")
        return super().write(vals)

    def do_scrap(self):
        if any(scrap.sudo().gs25_date_check_id and not scrap._gs25_dc_native_allowed() for scrap in self):
            raise AccessError("Chỉ xác nhận Scrap từ phiếu xử lý Date Check.")
        return super().do_scrap()


class DateCheckStockLine(models.Model):
    _inherit = "stock.move.line"

    def _gs25_check_dc_source(self):
        self.picking_id._gs25_check_dc_edit()
        if any(scrap.sudo().gs25_date_check_id and not scrap._gs25_dc_native_allowed()
               for scrap in self.sudo().move_id.scrap_id):
            raise AccessError("Không sửa di chuyển Scrap của Date Check.")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            picking = self.env["stock.picking"].browse(vals.get("picking_id", self.env.context.get("default_picking_id")))
            move = self.env["stock.move"].browse(vals.get("move_id", self.env.context.get("default_move_id")))
            picking._gs25_check_dc_edit()
            move._gs25_check_dc_source()
        return super().create(vals_list)

    def write(self, vals):
        if {"quantity", "lot_id", "lot_name", "location_id", "location_dest_id", "product_id", "product_uom_id",
            "owner_id", "package_id", "result_package_id", "picking_id", "move_id"}.intersection(vals):
            self._gs25_check_dc_source()
            if vals.get("picking_id"):
                self.env["stock.picking"].browse(vals["picking_id"])._gs25_check_dc_edit()
            if vals.get("move_id"):
                self.env["stock.move"].browse(vals["move_id"])._gs25_check_dc_source()
        return super().write(vals)

    def unlink(self):
        self._gs25_check_dc_source()
        return super().unlink()


class DateCheckStockMove(models.Model):
    _inherit = "stock.move"

    def _gs25_check_dc_source(self):
        self.picking_id._gs25_check_dc_edit()
        if any(scrap.sudo().gs25_date_check_id and not scrap._gs25_dc_native_allowed() for scrap in self.sudo().scrap_id):
            raise AccessError("Không sửa dịch chuyển Scrap của Date Check.")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            picking = self.env["stock.picking"].browse(vals.get("picking_id", self.env.context.get("default_picking_id")))
            if not _create_for.get() or picking.sudo().gs25_date_check_id.id != _create_for.get():
                picking._gs25_check_dc_edit()
        return super().create(vals_list)

    def write(self, vals):
        if {"quantity", "product_id", "product_uom_qty", "product_uom", "move_line_ids", "state", "picking_id",
            "location_id", "location_dest_id"}.intersection(vals):
            self._gs25_check_dc_source()
            if vals.get("picking_id"):
                self.env["stock.picking"].browse(vals["picking_id"])._gs25_check_dc_edit()
        return super().write(vals)

    def _action_done(self, cancel_backorder=False):
        self._gs25_check_dc_source()
        return super()._action_done(cancel_backorder=cancel_backorder)
