from collections import defaultdict
from datetime import datetime
from math import fsum

from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.tools.misc import format_date, format_datetime


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _gs25_dispatch_product_rows(self, picking):
        moves = self.env["stock.move"].search([
            ("picking_id", "=", picking.id), ("state", "!=", "cancel"),
        ], order="id")
        by_product = moves.grouped("product_id")
        rows = []
        for product, group in by_product.items():
            unit = product.uom_id
            requested = unit.round(fsum(group.mapped("product_qty")))
            allocated = unit.round(fsum(
                move.product_uom._compute_quantity(move.quantity, unit, round=False)
                for move in group
            ))
            remaining = max(0, unit.round(requested - allocated))
            done = picking.state == "done"
            rows.append({
                "id": product.id, "name": product.name, "code": product.default_code,
                "barcode": product.barcode, "uom": unit.name, "uom_id": unit.id, "requested": requested,
                "allocated": allocated if not done else None, "exported": allocated if done else None,
                "verified": allocated if picking.gs25_dispatch_checked_at else None,
                "remaining": remaining, "complete": not remaining,
                "status": (_("Đã xuất một phần") if remaining else _("Đã xuất")) if done else (
                    _("Đã kiểm tra") if picking.gs25_dispatch_checked_at and allocated else
                    _("Đủ phân bổ") if not remaining else
                    _("Chưa phân bổ") if not allocated else _("Phân bổ một phần")
                ),
            })
        return rows

    def _gs25_dispatch_plan(self, picking, page, query, filter_key):
        if (type(page) is not int or page < 0 or not isinstance(query, str) or len(query) > 120
                or filter_key not in ("all", "remaining", "complete")):
            raise AccessError(_("Tham số danh sách không hợp lệ."))
        rows = self._gs25_dispatch_product_rows(picking)
        term = query.strip().casefold()
        if term:
            rows = [
                row for row in rows
                if any(term in (row[field] or "").casefold() for field in ("name", "code", "barcode"))
            ]
        if filter_key != "all":
            rows = [row for row in rows if row["complete"] == (filter_key == "complete")]

        total = len(rows)
        size = 25
        page = min(page, max(0, (total - 1) // size))
        visible = rows[page * size:(page + 1) * size]
        lines = self._gs25_dispatch_lot_lines(picking, [row["id"] for row in visible])
        for row in visible:
            product_lines = lines.get(row["id"], self.env["stock.move.line"])
            lots = product_lines.lot_id.sorted(lambda lot: (lot.removal_date or datetime.max, lot.id))
            row.update({
                "lot_count": len(lots),
                "lots": [{
                    "id": lot.id, "name": lot.name,
                    "expiration": self._gs25_dispatch_date(lot.expiration_date),
                    "removal": self._gs25_dispatch_date(lot.removal_date),
                } for lot in lots[:3]],
                "missing_expiration": any(not lot.expiration_date for lot in lots),
                "missing_removal": any(not lot.removal_date for lot in lots),
            })
        return self._gs25_workspace_page([], visible, total, page)

    def _gs25_dispatch_lot_lines(self, picking, product_ids):
        lines = self.env["stock.move.line"].search([
            ("picking_id", "=", picking.id), ("product_id", "in", product_ids),
            ("move_id.state", "!=", "cancel"),
        ])
        return {product.id: group for product, group in lines.grouped("product_id").items()}

    def _gs25_dispatch_datetime(self, value):
        return format_datetime(self.env, value) if value else None

    def _gs25_dispatch_date(self, value):
        return format_date(self.env, fields.Datetime.context_timestamp(self, value).date()) if value else None

    def _gs25_dispatch_display_record(self, kind, picking_id):
        if kind not in ("dispatch", "source_dispatch"):
            raise AccessError(_("Loại chứng từ không hợp lệ."))
        return self._gs25_workspace_record(kind, picking_id)

    @api.model
    def gs25_dispatch_product_details(self, picking_id, product_id, kind="dispatch"):
        picking = self._gs25_dispatch_display_record(kind, picking_id)
        if type(product_id) is not int:
            raise AccessError(_("Sản phẩm không hợp lệ."))
        product = next((row for row in self._gs25_dispatch_product_rows(picking) if row["id"] == product_id), None)
        if not product:
            raise AccessError(_("Sản phẩm không có trên phiếu xuất này."))
        lines = self._gs25_dispatch_lot_lines(picking, [product_id]).get(product_id, self.env["stock.move.line"])
        return {
            "product": product,
            "tracked": bool(lines and lines[0].product_id.tracking != "none"),
            "lines": [{
                "id": line.id, "lot": line.lot_id.name, "expiration": self._gs25_dispatch_date(line.lot_id.expiration_date),
                "removal": self._gs25_dispatch_date(line.lot_id.removal_date),
                "quantity": line.quantity, "uom": line.product_uom_id.name,
                "editor": self._gs25_workspace_row(kind, "moves", picking, line).get("editor"),
            } for line in lines.sorted(lambda line: (line.lot_id.removal_date or datetime.max, line.id))],
        }

    def _gs25_dispatch_documents(self, picking):
        """Derive targets from the source DW and apply native read rules to each target."""
        proposal = picking.gs25_proposal_id
        if not proposal.has_access("read"):
            proposal = self.env["gs25.replenishment.proposal"]
        receipts = self.search([
            ("id", "in", picking.gs25_related_receipt_ids.ids), ("company_id", "=", picking.company_id.id),
            ("gs25_receipt_scope", "=", True),
        ], order="id")
        dispatches = self.search([
            ("company_id", "=", picking.company_id.id), ("gs25_proposal_id", "=", picking.gs25_proposal_id.id),
            "|", ("id", "=", picking.backorder_id.id), ("backorder_id", "=", picking.id),
        ], order="id")
        return {"proposal": proposal, "receipt": receipts, "dispatch": picking, "backorder": dispatches}

    @api.model
    def gs25_dispatch_open_document(self, picking_id, target, target_id, kind="dispatch"):
        picking = self._gs25_dispatch_display_record(kind, picking_id)
        if not isinstance(target, str) or type(target_id) is not int:
            raise AccessError(_("Chứng từ không hợp lệ."))
        documents = self._gs25_dispatch_documents(picking)
        record = documents[target].filtered(lambda item: item.id == target_id) if target in documents else None
        if not record:
            raise AccessError(_("Chứng từ không khả dụng trong phạm vi của bạn."))
        record.check_access("read")
        if target == "receipt" and kind == "source_dispatch":
            try:
                return self.gs25_workspace_open("receipt", record.id)
            except AccessError:
                pass  # The existing stock read scope still permits the native form.
        if target == "proposal":
            action_xmlid = "gs25_replenishment.action_gs25_replenishment_proposals"
            view_xmlid = "gs25_replenishment.view_gs25_replenishment_proposal_form"
        else:
            action_xmlid = "stock.action_picking_tree_all"
            view_xmlid = "stock.view_picking_form"
        action = self.env["ir.actions.actions"]._for_xml_id(action_xmlid)
        action.update(res_id=record.id, views=[(self.env.ref(view_xmlid).id, "form")], view_mode="form")
        return action

    def _gs25_dispatch_view(self, picking, kind, operations):
        documents = self._gs25_dispatch_documents(picking)
        proposal = documents["proposal"]
        rows = self._gs25_dispatch_product_rows(picking)
        exported = picking.state == "done"
        handed = exported and bool(picking.gs25_dispatch_handed_at)
        cancelled = picking.state == "cancel"
        status = picking.gs25_dispatch_progress
        received = bool(picking.gs25_dispatch_received_at)
        checked = bool(picking.gs25_dispatch_checked_at)
        operator = picking.user_id.name or picking.gs25_dispatch_received_by.name
        missing = sum(not row["complete"] for row in rows)
        prep_done = sum(bool(row["verified"]) and row["complete"] for row in rows)
        checked_count = sum(bool(row["verified"]) for row in rows)
        shipped_count = sum(bool(row["exported"]) for row in rows)
        steps = [
            (_("Tiếp nhận yêu cầu"), received, status == "request"),
            (_("Chuẩn bị hàng"), checked, status == "preparing"),
            (_("Kiểm tra hàng"), checked, False),
            (_("Xuất kho"), exported, status == "checked"),
            (_("Bàn giao"), handed, exported and not handed),
        ]
        totals = defaultdict(list)
        for row in rows:
            totals[(row["uom_id"], row["uom"])].append(row)
        units = [{
            "id": unit_id, "label": label,
            **{key: fsum(row[key] or 0 for row in group)
               for key in ("requested", "allocated", "verified", "exported")},
        } for (unit_id, label), group in sorted(totals.items(), key=lambda item: item[0][1])]
        next_step = {
            "request": (_("Tiếp nhận yêu cầu soạn hàng"), _("Chưa ghi nhận người và thời điểm tiếp nhận.")),
            "preparing": (
                _("Đối chiếu phân bổ và hoàn tất checklist"),
                _("Có SKU chưa đủ lượng phân bổ. Đối chiếu lượng thực tế trước khi kiểm tra.") if missing else
                _("Lượng phân bổ đã đủ. Đối chiếu hàng thực tế và kiểm tra trước khi xuất."),
            ),
            "checked": (_("Xác nhận bàn giao để hoàn tất xuất kho"), _("Đã có checklist. Kiểm tra lại nếu lượng hoặc lô thay đổi.")),
            "handed": (_("Theo dõi tiếp nhận tại cửa hàng"), _("Đã có mốc bàn giao của kho tổng.")),
            "legacy": (_("Đối chiếu mốc bàn giao"), _("Phiếu đã xuất, chưa ghi nhận bàn giao trên hệ thống.")),
        }.get(status, (_("Đối chiếu chứng từ"), _("Phiếu không có thao tác tiếp theo.")))
        if kind == "source_dispatch" and not exported and not cancelled:
            next_step = (_("Theo dõi tiến độ xử lý tại kho tổng"), next_step[1])
        elif not operations and not exported and not cancelled:
            next_step = (_("Theo dõi phiếu trong phạm vi được phép"), next_step[1])

        events = [
            self._gs25_dispatch_event(_("Tiếp nhận yêu cầu"), picking.gs25_dispatch_received_at,
                                      picking.gs25_dispatch_received_by.name, _("Chưa tiếp nhận")),
            self._gs25_dispatch_event(_("Kiểm tra trước xuất"), picking.gs25_dispatch_checked_at,
                                      picking.gs25_dispatch_checked_by.name, _("Chưa chốt checklist")),
            self._gs25_dispatch_event(_("Xuất kho"), picking.date_done if exported else False, None, _("Chưa xuất")),
            self._gs25_dispatch_event(_("Bàn giao"), picking.gs25_dispatch_handed_at if handed else False,
                                      picking.gs25_dispatch_handed_by.name, _("Chưa ghi nhận")),
        ]
        status_label = (_("Đã xuất · Chưa ghi nhận bàn giao") if exported and not handed else
                        _("Đã kiểm tra · Chờ xuất") if status == "checked" else
                        self._gs25_workspace_status(kind, picking))
        return {
            "status": status_label,
            "tone": "done" if handed else "warning" if exported or cancelled else "active",
            "proposal": {"kind": "proposal", "id": proposal.id, "title": proposal.name} if proposal else None,
            "facts": [
                {"label": _("Kho xuất"), "value": picking.picking_type_id.warehouse_id.name},
                {"label": _("Cửa hàng nhận"), "value": proposal.warehouse_id.name},
                {"label": _("Người phụ trách"), "value": operator},
                {"label": _("Dự kiến giao hàng"), "value": self._gs25_dispatch_datetime(picking.scheduled_date)},
                {"label": _("Mốc gần nhất"), "value": next((event["date"] for event in reversed(events) if event["date"]), None)},
            ],
            "steps": [{"label": label, "state": "done" if complete else "current" if current and not cancelled else "waiting"}
                      for label, complete, current in steps],
            "metrics": [
                {"label": _("SKU cần chuẩn bị"), "value": len(rows)},
                {"label": _("SKU đã chuẩn bị đủ theo kiểm tra"), "value": prep_done if checked else 0 if not received and not exported else None, "tone": "done"},
                {"label": _("SKU đã kiểm tra"), "value": checked_count if checked else None if exported else 0, "tone": "done"},
                {"label": _("SKU chưa đủ phân bổ"), "value": missing if not exported and not cancelled else None, "tone": "warning"},
                {"label": _("SKU đã xuất"), "value": shipped_count if exported else 0, "tone": "done"},
                {"label": _("SKU đã bàn giao"), "value": shipped_count if handed else None if exported else 0, "tone": "done"},
            ],
            "next": next_step[0], "condition": next_step[1],
            "operator": operator or (_("Kho tổng") if not exported else None),
            "events": events, "checked": checked, "received": received,
            "checklist": [{
                "label": picking._fields[name].string, "done": bool(picking[name]) and checked,
            } for name in ("gs25_check_items", "gs25_check_lots", "gs25_check_packaging", "gs25_check_ready")
               if name != "gs25_check_lots" or picking.gs25_dispatch_needs_lots],
            "documents": [self._gs25_dispatch_document_row(picking, key, doc, status_label)
                          for key, records in documents.items() for doc in records],
            "handed": handed, "exported": exported, "carrier": picking.gs25_dispatch_carrier,
            "units": units,
        }

    def _gs25_dispatch_event(self, label, date, user, pending):
        return {"label": label, "user": user, "date": self._gs25_dispatch_datetime(date), "pending": pending}

    def _gs25_dispatch_document_row(self, picking, kind, doc, status):
        if kind == "proposal":
            label, when, user = _("Đề xuất nguồn"), doc.proposal_date, doc.approved_by_id.name
            note = _("Nguồn cấp hàng")
        elif kind == "receipt":
            label, when, user = _("Phiếu tiếp nhận"), doc.gs25_received_at or doc.scheduled_date, doc.gs25_received_by.name
            note = _("Cửa hàng nhận hàng")
        elif kind == "backorder":
            label, when, user = _("Phiếu xuất liên quan"), doc.date_done or doc.scheduled_date, doc.user_id.name
            note = _("Backorder của %s", doc.backorder_id.name)
        else:
            label, when, user = _("Phiếu xuất kho tổng"), doc.date_done or doc.scheduled_date, doc.user_id.name
            note = _("Phiếu đang mở")
        status_kind = "dispatch" if kind == "backorder" else kind
        return {
            "kind": kind, "id": doc.id, "title": doc.name, "label": label, "note": note,
            "status": status if kind == "dispatch" else self._gs25_workspace_status(status_kind, doc),
            "user": user, "date": self._gs25_dispatch_datetime(when),
            "done": doc.state in ("done", "ordered"),
        }
