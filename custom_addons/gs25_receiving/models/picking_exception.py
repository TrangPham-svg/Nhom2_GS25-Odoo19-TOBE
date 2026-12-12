from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError


class StockPicking(models.Model):
    _inherit = "stock.picking"

    gs25_exception_ids = fields.One2many("gs25.receiving.exception", "picking_id", readonly=True, copy=False)
    gs25_exception_count = fields.Integer(compute="_compute_gs25_exception_count", string="Hồ sơ ngoại lệ")

    @api.depends("gs25_exception_ids.state")
    @api.depends_context("uid")
    def _compute_gs25_exception_count(self):
        cases = self.env["gs25.receiving.exception"]
        rows = cases._read_group([("picking_id", "in", self.ids)], ["picking_id"], ["__count"]) \
            if cases.has_access("read") else []
        counts = {picking.id: count for picking, count in rows}
        for picking in self:
            picking.gs25_exception_count = counts.get(picking.id, 0)

    def _gs25_receiving_protected_fields(self):
        return super()._gs25_receiving_protected_fields() | {"gs25_exception_ids"}

    def _gs25_after_count_confirmed(self, lines):
        super()._gs25_after_count_confirmed(lines)
        values = [{
            "count_line_id": line.id, "kind": line.result, "product_id": line.actual_product_id.id,
            "uom_id": line.expected_uom_id.id if line.result == "shortage" else line.uom_id.id,
            "quantity": line.counted_qty if line.result in ("wrong", "extra") else abs(line.difference_qty),
            "lot_id": line.source_lot_id.id if line.result == "shortage" else False,
            "recorded_by": line.counted_by.id, "recorded_at": line.counted_at, "source_note": line.note,
        } for line in lines if line.result in ("shortage", "excess", "wrong", "extra")]
        self.env["gs25.receiving.exception"]._gs25_sync(self, "sl", values)

    def _gs25_after_quality_confirmed(self, lines):
        super()._gs25_after_quality_confirmed(lines)
        values = []
        for line in lines.filtered("rejected_qty"):
            count = line.count_line_id
            verified = line.lot_check == "match" and line.lot_id.sudo().product_id == line.product_id
            base = {
                "count_line_id": count.id, "quality_line_id": line.id, "kind": "quality",
                "product_id": line.product_id.id, "uom_id": line.uom_id.id,
                "lot_id": line.lot_id.id if verified else False, "observed_lot": line.observed_lot,
                "expiration_snapshot": line.expiration_snapshot, "recorded_by": line.checked_by.id,
                "recorded_at": line.checked_at, "source_note": line.note,
                "overlap_status": "pending" if count.result in ("excess", "wrong", "extra") else "none",
            }
            for kind, quantity in (("rejected", line.failed_qty), ("verify", line.verification_qty)):
                if quantity:
                    reasons = line.reason_allocation_ids.filtered(lambda item: item.bucket == kind).reason_id
                    values.append(dict(base, quantity=quantity, hold_kind=kind,
                                       split_quality_reason_ids=[(6, 0, reasons.ids)]))
        self.env["gs25.receiving.exception"]._gs25_sync(self, "kd", values)

    def _gs25_reopen_receiving(self, operation, reason):
        self._gs25_lock_receiving(manager=True)
        affected = self.gs25_exception_ids.filtered(lambda case: operation == "recount" or case.kind == "kd")
        if affected.filtered("forwarded_at"):
            raise ValidationError("Hồ sơ nguồn đã chuyển kho tổng. Chờ quy trình đối soát trước khi thay đổi kết quả.")
        result = super()._gs25_reopen_receiving(operation, reason)
        for case in affected.filtered(lambda case: case.state != "cancelled"):
            case._gs25_update({"state": "supplement" if case.first_submitted_at else "draft",
                               "confirmed_by": False, "confirmed_at": False})
            case._gs25_log("Kết quả nguồn được mở lại. Phiên bản hiện tại đã lỗi thời.")
        return result

    def action_gs25_exceptions(self):
        self.ensure_one()
        self.check_access("read")
        if not self.gs25_receipt_scope or not self.env["gs25.receiving.exception"].has_access("read"):
            raise AccessError("Bạn không có quyền truy xuất hồ sơ ngoại lệ của phiếu này.")
        action = self.env["ir.actions.actions"]._for_xml_id("gs25_receiving.action_exception_sl")
        action.update(name="Hồ sơ ngoại lệ của chuyến", domain=[("picking_id", "=", self.id)])
        return action

    def action_gs25_sync_exceptions(self):
        self.ensure_one()
        self._gs25_lock_receiving(manager=True)
        if self.gs25_count_state != "confirmed":
            raise ValidationError("Hãy xác nhận kết quả kiểm đếm hiện hành trước.")
        self._gs25_after_count_confirmed(self._gs25_current_count())
        if self.gs25_quality_state == "confirmed":
            self._gs25_after_quality_confirmed(self._gs25_current_quality())
        self._gs25_write_receipt({"write_date": fields.Datetime.now()})
        return self.action_gs25_exceptions()
