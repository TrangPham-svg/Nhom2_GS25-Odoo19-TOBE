from collections import defaultdict
from math import isfinite

from odoo import _, api, models
from odoo.exceptions import AccessError, ValidationError
from odoo.fields import Domain
from odoo.tools.misc import format_datetime


class StockPicking(models.Model):
    _inherit = "stock.picking"

    @api.model
    def gs25_workspace_generate_proposal(self):
        if "proposals" not in self._gs25_workspace_queues():
            raise AccessError(_("Bạn không có quyền lập đề xuất."))
        action = self.env["gs25.replenishment.proposal"].action_gs25_generate_proposal()
        if action.get("res_model") == "gs25.replenishment.proposal":
            return {"id": self._gs25_workspace_record("proposal", action["res_id"]).id}
        return {"notification": action}

    def _gs25_workspace_dx_commands(self, proposal):
        return {
            "submit": (proposal.can_edit_draft, _("Gửi lại") if proposal.submitted_date else _("Gửi duyệt"), proposal.action_submit),
            "approve": (proposal.can_review, _("Duyệt đề xuất"), proposal.action_approve),
            "order": (proposal.can_order, _("Xác nhận đặt hàng"), proposal.action_create_supply_order),
            "refresh": (proposal.can_edit_draft, _("Cập nhật số liệu tồn"), proposal.action_refresh_lines),
            "return": (proposal.can_review, _("Trả bổ sung"), proposal.action_open_return_wizard),
            "reject": (proposal.can_review, _("Từ chối"), proposal.action_open_reject_wizard),
            "cancel": (proposal.can_cancel, _("Hủy đề xuất"), proposal.action_cancel),
            "delete": (proposal.can_delete_draft, _("Xóa phiếu nháp"), proposal.action_delete_draft),
        }

    @api.model
    def gs25_workspace_proposal_action(self, record_id, operation, values=None):
        proposal = self._gs25_workspace_record("proposal", record_id)
        if not isinstance(operation, str):
            raise AccessError(_("Thao tác không hợp lệ."))
        lines = self.env["gs25.replenishment.proposal.line"]
        if operation == "remove":
            proposal._gs25_lock_records()
            proposal.invalidate_recordset(["can_remove_lines", "submitted_date", "returned_date"])
            if not proposal.can_remove_lines or proposal.submitted_date or proposal.returned_date:
                raise AccessError(_("Không thể bỏ dòng trên phiếu này."))
            if not isinstance(values, list) or not values or any(type(i) is not int or i <= 0 for i in values):
                raise ValidationError(_("Danh sách dòng không hợp lệ."))
            selected = lines.search([("id", "in", values), ("proposal_id", "=", proposal.id)])
            if len(selected) != len(set(values)):
                raise AccessError(_("Có dòng nằm ngoài phạm vi của phiếu."))
            selected.unlink()
        elif operation == "adjust":
            if not proposal.can_review or not isinstance(values, dict) or set(values) != {"id", "quantity", "reason"}:
                raise AccessError(_("Không thể điều chỉnh lượng duyệt."))
            if type(values["id"]) is not int or type(values["quantity"]) not in (int, float) or not isinstance(values["reason"], str):
                raise ValidationError(_("Dữ liệu điều chỉnh không hợp lệ."))
            line = lines.search([("id", "=", values["id"]), ("proposal_id", "=", proposal.id)])
            if not line:
                raise AccessError(_("Dòng không thuộc phiếu này."))
            quantity, reason = values["quantity"], values["reason"].strip()
            if not isfinite(quantity) or quantity < 0:
                raise ValidationError(_("Lượng duyệt không hợp lệ."))
            if line.uom_id.compare(quantity, line.suggested_qty) and not reason:
                raise ValidationError(_("Vui lòng nhập lý do điều chỉnh lượng duyệt."))
            line.write({"approved_qty": quantity, "adjust_reason": reason})
        else:
            commands = self._gs25_workspace_dx_commands(proposal)
            if operation not in commands or not commands[operation][0]:
                raise AccessError(_("Phiếu đã đổi trạng thái hoặc bạn không có quyền thực hiện."))
            result = commands[operation][2]()
            if isinstance(result, dict) and result.get("target") == "new":
                result.setdefault("views", [(False, "form")])
                return {"wizard": result}
        return {"deleted": operation == "delete"}

    def _gs25_workspace_dx_info(self, proposal):
        central = proposal.company_id._gs25_get_central_warehouse()
        facts = [
            {"label": _("Cửa hàng"), "value": proposal.warehouse_id.display_name},
            {"label": _("Người lập"), "value": proposal.requested_by_id.name},
            {"label": _("Sản phẩm"), "value": len(proposal.line_ids)},
        ]
        if central and central.has_access("read"):
            facts.append({"label": _("Nguồn cung ứng"), "value": central.display_name})
        for label, date in [(_("Đã gửi"), proposal.submitted_date), (_("Đã duyệt"), proposal.approved_date)]:
            if date:
                facts.append({"label": label, "value": format_datetime(self.env, date)})
        for label, reason in [(_("Lý do trả bổ sung"), proposal.return_reason),
                              (_("Lý do từ chối"), proposal.reject_reason), (_("Lý do hủy"), proposal.cancel_reason)]:
            if reason:
                facts.append({"label": label, "value": reason})
        return {
            "facts": facts,
            "commands": [{"key": key, "label": label} for key, (permitted, label, method)
                         in self._gs25_workspace_dx_commands(proposal).items() if permitted],
            "can_remove": bool(proposal.can_remove_lines and not proposal.submitted_date and not proposal.returned_date),
            "can_adjust": bool(proposal.can_review),
        }

    def _gs25_workspace_dx_trips(self, proposal, page, query):
        central = proposal.company_id._gs25_get_central_warehouse()
        scope = Domain("gs25_receipt_scope", "=", True)
        if central:
            scope |= Domain("picking_type_id", "=", central.out_type_id.id)
        documents, total, page = self._gs25_workspace_search(
            self, scope & Domain("gs25_proposal_id", "=", proposal.id)
            & Domain("company_id", "=", proposal.company_id.id), ["name"], page, query,
        )
        rows = []
        source_ids = documents.filtered("gs25_receipt_scope").gs25_dispatch_ids.ids
        sources = self.search([("id", "in", source_ids), ("gs25_proposal_id", "=", proposal.id),
                               ("company_id", "=", proposal.company_id.id)])
        for document in documents:
            receiving = document.gs25_receipt_scope
            kind = "receipt" if receiving else "source_dispatch"
            progress = self._gs25_workspace_status(kind, document)
            handover = document.gs25_dispatch_handed_at if not receiving else None
            if not receiving and document.state == "done":
                progress = _("Đã xuất · Đã bàn giao") if handover else _("Đã xuất · Thiếu mốc bàn giao")
            source_names = ", ".join((document.gs25_dispatch_ids & sources).mapped("name")) if receiving else ""
            cells = [document.name, _("Tiếp nhận") if receiving else _("Xuất kho tổng"), source_names or "—", progress]
            cells += [format_datetime(self.env, value) if value else "—"
                      for value in (document.scheduled_date, handover)]
            rows.append({"id": document.id, "kind": kind, "cells": cells})
        return self._gs25_workspace_page(
            [_("Chứng từ"), _("Chặng"), _("DW nguồn"), _("Tiến độ"), _("Dự kiến"), _("Bàn giao thực tế")], rows, total, page,
        )

    def _gs25_workspace_dx_quantities(self, proposal, products):
        values = defaultdict(dict)
        if not products or proposal.state != "ordered":
            return values
        pickings = proposal._gs25_gw_source_pickings()
        central = proposal.company_id._gs25_get_central_warehouse()
        dispatches = pickings.filtered(lambda p: central and p.picking_type_id == central.out_type_id)
        regular = dispatches._gs25_regular_dispatches()
        receipts = pickings.filtered("gs25_receipt_scope")
        stores = self.search([
            ("gs25_inventory_receipt_id", "in", receipts.ids),
            ("gs25_inventory_destination", "=", "store"), ("state", "=", "done"),
            ("company_id", "=", proposal.company_id.id),
        ])

        def add(product, uom, quantity, bucket):
            data = values[product.id]
            data[bucket] = data.get(bucket, 0) + uom._compute_quantity(quantity, product.uom_id, round=False)

        move_model = self.env["stock.move"]
        if move_model.has_access("read"):
            for move in move_model.search([
                ("picking_id", "in", (regular | stores).ids), ("product_id", "in", products.ids),
                ("state", "!=", "cancel"), ("company_id", "=", proposal.company_id.id),
            ]):
                if move.state == "done":
                    add(move.product_id, move.product_uom, move.quantity,
                        "stored" if move.picking_id in stores else "shipped")
                elif move.picking_id in regular:
                    add(move.product_id, move.product_uom, move.product_uom_qty, "pending")
        count = self.env["gs25.receiving.count.line"]
        if receipts and count.has_access("read"):
            for line in count.search([
                ("picking_id", "in", receipts.filtered(lambda p: p.gs25_count_state == "confirmed").ids),
                ("actual_product_id", "in", products.ids), ("is_counted", "=", True),
            ]).filtered(lambda l: l.revision == l.picking_id.gs25_count_revision):
                add(line.actual_product_id, line.uom_id, line.counted_qty, "received")
                if line.actual_product_id == line.expected_product_id:
                    shipped = line.expected_uom_id._compute_quantity(line.shipped_qty, line.uom_id, round=False)
                    add(line.actual_product_id, line.uom_id, abs(line.counted_qty - shipped), "discrepancy")
        qc = self.env["gs25.receiving.quality.line"]
        if receipts and qc.has_access("read"):
            for line in qc.search([
                ("picking_id", "in", receipts.filtered(lambda p: p.gs25_quality_state == "confirmed").ids),
                ("product_id", "in", products.ids),
            ]).filtered(lambda l: l.revision == l.picking_id.gs25_quality_revision
                        and l.count_line_id.revision == l.picking_id.gs25_count_revision):
                add(line.product_id, line.uom_id, line.accepted_qty, "accepted")
                if line.picking_id.state == "done":
                    add(line.product_id, line.uom_id, line.gs25_sale_qty, "intake")
                add(line.product_id, line.uom_id, line.failed_qty, "failed")
                add(line.product_id, line.uom_id, line.verification_qty, "verify")
        return values

    def _gs25_workspace_dx_products(self, proposal, page, query):
        rows, total, page = self._gs25_workspace_search(
            self.env["gs25.replenishment.proposal.line"], Domain("proposal_id", "=", proposal.id),
            ["product_id.name", "product_id.default_code", "product_id.barcode"], page, query,
        )
        quantities = self._gs25_workspace_dx_quantities(proposal, rows.product_id)
        ordered = proposal.state == "ordered"
        result = []
        for line in rows:
            product = line.product_id
            amounts = quantities[product.id]
            progress = [line.uom_id.round(product.uom_id._compute_quantity(amounts[key], line.uom_id, round=False))
                        if key in amounts else "—"
                        for key in ("shipped", "pending", "received", "accepted", "intake", "stored", "discrepancy", "failed", "verify")]
            identity = "\n".join(filter(None, [product.name, product.default_code, product.barcode]))
            cells = [identity, line.uom_id.name, line.suggested_qty]
            if ordered:
                cells += [line.approved_qty, line.approved_qty, *progress]
            else:
                cells += [line.eligible_on_hand_qty if line.qualified_snapshot else "—", line.forecast_qty, "%s – %s" % (line.min_qty, line.max_qty),
                          line.approved_qty if proposal.show_approved_qty or proposal.can_review else "—"]
            facts = [(_("Đơn vị"), line.uom_id.name), (_("Đề xuất"), line.suggested_qty),
                     (_("Tồn vật lý"), line.on_hand_qty), (_("Dự báo"), line.forecast_qty),
                     (_("Bội số đặt"), line.pack_qty or "—")]
            if line.qualified_snapshot:
                facts += [(_("Tồn đủ điều kiện"), line.eligible_on_hand_qty),
                          (_("Khả dụng đủ điều kiện"), line.eligible_available_qty),
                          (_("Thiếu nguồn lúc lập"), line.source_shortage_qty)]
            result.append({"id": line.id, "cells": cells,
                           "facts": [{"label": label, "value": value} for label, value in facts],
                           "approval": {"quantity": line.approved_qty, "reason": line.adjust_reason or ""}
                           if proposal.can_review else False})
        headers = [_("Sản phẩm / mã / barcode"), _("ĐVT"), _("Đề xuất")]
        headers += ([_("Duyệt"), _("Đặt"), _("Đã xuất"), _("Chờ xuất"), _("Đã đếm"), _("QC đạt"), _("Nhập đạt"), _("Đã lưu"),
                     _("Lệch SL"), _("Không đạt"), _("Chờ xác minh")] if ordered else
                    [_("Tồn đủ điều kiện"), _("Dự báo"), _("Min – Max"), _("Duyệt")])
        return self._gs25_workspace_page(headers, result, total, page)
