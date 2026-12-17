from collections import defaultdict
from datetime import datetime
from math import fsum

from odoo import _, api, models
from odoo.exceptions import AccessError
from odoo.tools.misc import format_datetime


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
                "barcode": product.barcode, "uom": unit.name, "requested": requested,
                "allocated": allocated, "remaining": remaining, "complete": not remaining,
                "status": (_("Đã xuất một phần") if remaining else _("Đã xuất")) if done else (
                    _("Đủ lượng đã ghi") if not remaining else
                    _("Chưa có lượng soạn") if not allocated else _("Còn phải soạn")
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
            lots = lines.get(row["id"], self.env["stock.move.line"]).lot_id
            row.update({
                "lot_count": len(lots), "lot": lots[:1].name if lots else None,
                "expiration": self._gs25_dispatch_datetime(lots.expiration_date) if len(lots) == 1 else None,
                "removal": self._gs25_dispatch_datetime(lots.removal_date) if len(lots) == 1 else None,
                "missing_expiration": any(not lot.expiration_date for lot in lots),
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

    @api.model
    def gs25_dispatch_product_details(self, picking_id, product_id):
        picking = self._gs25_workspace_record("dispatch", picking_id)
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
                "id": line.id, "lot": line.lot_id.name, "expiration": self._gs25_dispatch_datetime(line.lot_id.expiration_date),
                "removal": self._gs25_dispatch_datetime(line.lot_id.removal_date),
                "quantity": line.quantity, "uom": line.product_uom_id.name,
                "editor": self._gs25_workspace_row("dispatch", "moves", picking, line).get("editor"),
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
    def gs25_dispatch_open_document(self, picking_id, target, target_id):
        picking = self._gs25_workspace_record("dispatch", picking_id)
        if not isinstance(target, str) or type(target_id) is not int:
            raise AccessError(_("Chứng từ không hợp lệ."))
        documents = self._gs25_dispatch_documents(picking)
        record = documents[target].filtered(lambda item: item.id == target_id) if target in documents else None
        if not record:
            raise AccessError(_("Chứng từ không khả dụng trong phạm vi của bạn."))
        record.check_access("read")
        if target == "proposal":
            action_xmlid = "gs25_replenishment.action_gs25_replenishment_proposals"
            view_xmlid = "gs25_replenishment.view_gs25_replenishment_proposal_form"
        else:
            action_xmlid = "stock.action_picking_tree_all"
            view_xmlid = "stock.view_picking_form"
        action = self.env["ir.actions.actions"]._for_xml_id(action_xmlid)
        action.update(res_id=record.id, views=[(self.env.ref(view_xmlid).id, "form")], view_mode="form")
        return action

    def _gs25_dispatch_view(self, picking):
        documents = self._gs25_dispatch_documents(picking)
        proposal = documents["proposal"]
        rows = self._gs25_dispatch_product_rows(picking)
        allocated = [row for row in rows if row["allocated"] > 0]
        exported = picking.state == "done"
        handed = exported and bool(picking.gs25_dispatch_handed_at)
        cancelled = picking.state == "cancel"
        status = picking.gs25_dispatch_progress
        steps = [
            (_("Tiếp nhận yêu cầu"), bool(picking.gs25_dispatch_received_at), status == "request"),
            (_("Chuẩn bị hàng"), bool(picking.gs25_dispatch_checked_at), status == "preparing"),
            (_("Kiểm tra hàng"), bool(picking.gs25_dispatch_checked_at), False),
            (_("Xuất kho"), exported, status == "checked"),
            (_("Bàn giao"), handed, exported and not handed),
        ]
        operator = picking.user_id.name or picking.gs25_dispatch_received_by.name
        checked = bool(picking.gs25_dispatch_checked_at)
        totals = defaultdict(lambda: {"requested": [], "allocated": []})
        for row in rows:
            for field, amounts in totals[row["uom"]].items():
                amounts.append(row[field])
        units = [{"label": label, **{key: fsum(values) for key, values in amounts.items()}}
                 for label, amounts in sorted(totals.items())]
        missing = sum(not row["complete"] for row in rows)
        next_step = {
            "request": (_("Tiếp nhận yêu cầu soạn hàng"), _("Ghi nhận người tiếp nhận trước khi kiểm tra.")),
            "preparing": (_("Soạn hàng và kiểm tra checklist"), _("Đối chiếu lượng đã soạn và lô có trên phiếu.")),
            "checked": (_("Xác nhận xuất và bàn giao"), _("Dùng kết quả checklist hiện tại để hoàn tất phiếu.")),
            "handed": (_("Theo dõi phiếu tiếp nhận tại cửa hàng"), _("Đã có mốc bàn giao của kho tổng.")),
            "legacy": (_("Đối chiếu thông tin bàn giao"), _("Phiếu đã xuất, chưa có mốc bàn giao trên hệ thống.")),
        }.get(status, (_("Đối chiếu chứng từ"), _("Phiếu không có thao tác tiếp theo.")))
        labels = {
            "proposal": _("Đề xuất nguồn"), "dispatch": _("Phiếu xuất kho tổng"),
            "receipt": _("Phiếu tiếp nhận"), "backorder": _("Chứng từ xuất liên quan"),
        }
        return {
            "status": _("Đã xuất · Chưa ghi nhận bàn giao") if exported and not handed
                      else self._gs25_workspace_status("dispatch", picking),
            "tone": "done" if handed else "warning" if exported or cancelled else "active",
            "facts": [
                {"label": _("Đề xuất nguồn"), "value": proposal.name},
                {"label": _("Kho xuất"), "value": picking.picking_type_id.warehouse_id.name},
                {"label": _("Kho nhận"), "value": proposal.warehouse_id.name},
                {"label": _("Người phụ trách"), "value": operator},
                {"label": _("Dự kiến giao hàng"), "value": self._gs25_dispatch_datetime(picking.scheduled_date)},
            ],
            "steps": [{"label": label, "state": "done" if complete else "current" if current and not cancelled else "waiting"}
                      for label, complete, current in steps],
            "metrics": [
                {"label": _("SKU cần chuẩn bị"), "value": len(rows)},
                {"label": _("SKU đủ lượng phân bổ"), "value": len(rows) - missing, "tone": "done"},
                {"label": _("SKU đã kiểm tra"), "value": len(allocated) if checked else (None if exported else 0), "tone": "done"},
                {"label": _("SKU còn phải soạn"), "value": missing if not exported and not cancelled else None, "tone": "warning"},
                {"label": _("SKU đã xuất"), "value": len(allocated) if exported else 0, "tone": "done"},
                {"label": _("SKU đã bàn giao"), "value": len(allocated) if handed else (None if exported else 0), "tone": "done"},
            ],
            "next": next_step[0], "condition": next_step[1], "operator": operator,
            "events": [
                {"label": _("Tiếp nhận yêu cầu"), "user": picking.gs25_dispatch_received_by.name,
                 "date": self._gs25_dispatch_datetime(picking.gs25_dispatch_received_at)},
                {"label": _("Kiểm tra hàng"), "user": picking.gs25_dispatch_checked_by.name,
                 "date": self._gs25_dispatch_datetime(picking.gs25_dispatch_checked_at)},
                {"label": _("Xuất kho"), "user": None,
                 "date": self._gs25_dispatch_datetime(picking.date_done) if exported else None},
                {"label": _("Bàn giao"), "user": picking.gs25_dispatch_handed_by.name,
                 "date": self._gs25_dispatch_datetime(picking.gs25_dispatch_handed_at) if handed else None},
            ],
            "documents": [{"kind": kind, "id": doc.id, "title": doc.name, "label": labels[kind]}
                          for kind, records in documents.items() for doc in records],
            "handed": handed, "exported": exported, "carrier": picking.gs25_dispatch_carrier,
            "units": units,
        }
