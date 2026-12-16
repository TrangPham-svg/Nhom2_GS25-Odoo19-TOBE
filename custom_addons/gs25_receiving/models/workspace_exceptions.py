from odoo import _, api, models
from odoo.exceptions import AccessError
from odoo.fields import Domain

from .exception_resolution import EVENT_LABELS, WORKFLOW


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _gs25_workspace_features(self, kind, record):
        features = super()._gs25_workspace_features(kind, record)
        if kind == "case":
            features.append("case_lines")
        if kind == "receipt" and record.gs25_can_shelf_from_receipt:
            features.append("shelf")
        return features

    def _gs25_workspace_operations(self, kind, record):
        actions = super()._gs25_workspace_operations(kind, record)
        if kind == "receipt":
            if record.gs25_can_finish_intake:
                actions.insert(0, ("intake", _("Đối chiếu và ghi nhận NVT/IN"), record.action_gs25_open_intake))
            if record.gs25_can_finish_store:
                actions.insert(0, ("store", _("Xác nhận lưu NVT/STOR"), record.action_gs25_store_accepted))
            if record.gs25_can_shelf_from_receipt:
                actions.append(("shelf_need", _("Kiểm tra nhu cầu lên kệ"), record.action_gs25_need_after_storage))
        elif kind == "transfer" and record.gs25_shelf_rule_id and record.state not in ("done", "cancel"):
            actions.extend([
                ("confirm_shelf", _("Xác nhận chuyển lên kệ"), record.action_gs25_confirm_shelf),
                ("cancel_shelf", _("Hủy phiếu lên kệ"), record.action_gs25_cancel_shelf),
            ])
        elif kind == "case" and not record.stale:
            if record.can_submit:
                actions.append(("submit_case", _("Gửi hồ sơ"), record.action_submit))
            if record.can_manage:
                if record.state == "submitted":
                    actions.extend([
                        ("confirm_case", _("Xác nhận hồ sơ"), record.action_confirm),
                        ("supplement_case", _("Yêu cầu bổ sung"), record.action_supplement),
                    ])
                if record.state == "confirmed":
                    actions.append(("forward_case", _("Chuyển kho tổng"), record.action_forward))
            for key, (role, initial_states, _end, _notify) in WORKFLOW.items():
                if record.state in initial_states and self.env.user.has_group("gs25_receiving.group_receiving_" + role):
                    actions.append(("workflow_" + key, _(EVENT_LABELS[key]),
                                    lambda operation=key: record._gs25_rc4_open(operation)))
        return actions

    def _gs25_workspace_shelf(self, record, page, query):
        action = record.action_gs25_need_after_storage()
        model = self.env["gs25.receiving.shelf.rule"]
        rules, total, page = self._gs25_workspace_search(
            model, Domain(action["domain"]), ["product_id.name", "product_id.default_code", "product_id.barcode"],
            page, query,
        )
        rows = [{
            "id": rule.id,
            "cells": [rule.product_id.display_name, rule.effective_qty, rule.need_qty, rule.transfer_qty,
                      rule.uom_id.name],
            "editor": {
                "key": "preview_shelf", "label": _("Nhu cầu bổ sung lên kệ"), "row_id": rule.id,
                "identity": rule.product_id.display_name,
                "facts": [rule.shelf_id.display_name, rule.lot_preview or _("Chưa có lô đủ điều kiện.")],
                "menu": [{"key": "preview_shelf", "label": _("Đối chiếu và lập phiếu NVT/INT")}] if rule.can_create_shelf else [],
            },
        } for rule in rules]
        return self._gs25_workspace_page(
            [_("Sản phẩm"), _("Tồn hiệu dụng"), _("Nhu cầu"), _("Có thể chuyển"), _("ĐVT")], rows, total, page,
        )

    def _gs25_workspace_case_lines(self, case, page, query):
        model = self.env["gs25.receiving.exception.line"]
        lines, total, page = self._gs25_workspace_search(
            model, Domain("exception_id", "=", case.id) & Domain("revision", "=", case.revision),
            ["product_id.name", "product_id.default_code", "lot_id.name", "observed_lot"], page, query,
        )
        rows = []
        for line in lines:
            label = dict(line._fields["kind"]._description_selection(self.env)).get(line.kind)
            cells = [
                line.product_id.display_name, line.observed_lot or line.lot_id.name or "—",
                label, line.quantity, line.uom_id.name, line.isolated_qty, line.posted_isolation_qty,
            ]
            facts = [
                _("DW giao: %s %s", line.shipped_qty, line.expected_uom_id.name or ""),
                _("Thực đếm: %s %s", line.counted_qty, line.uom_id.name),
                _("Đạt QC: %s", line.accepted_qty) if line.quality_line_id else _("Nguồn: kiểm đếm"),
            ]
            menu = [{"key": key, "label": title} for key, title, _method in self._gs25_workspace_case_line_actions(line)]
            rows.append({"id": line.id, "cells": cells, "editor": {
                "key": "case_line", "label": _("Dòng ngoại lệ"), "row_id": line.id,
                "identity": cells[0] + " · " + cells[1], "facts": facts, "menu": menu,
            }})
        return self._gs25_workspace_page(
            [_("Sản phẩm"), _("Lô"), _("Loại"), _("Lượng ngoại lệ"), _("ĐVT"),
             _("Giữ vật lý"), _("Cách ly Odoo")], rows, total, page,
        )

    def _gs25_workspace_case_line_actions(self, line):
        actions = []
        origin = line.quality_line_id or line.count_line_id
        if origin and origin.has_access("read") and origin.picking_id.has_access("read"):
            actions.append(("case_origin", _("Xem dữ liệu nguồn"), origin.action_gs25_gw_open_line))
        for name, label, allowed, method in [
            ("case_isolate", _("Ghi nhận giữ vật lý"), line.can_isolate, line.action_isolate),
            ("case_adjust_hold", _("Điều chỉnh giữ vật lý"), line.can_adjust_isolation, line.action_adjust_isolation),
            ("case_explain", _("Bổ sung giải trình"), line.can_edit, line.action_edit_explanation),
            ("case_plan", _("Lập phương án"), line.can_respond_rc4, line.action_rc4_plan),
            ("case_plans", _("Xem phương án"), line.can_view_plans, line.action_plans),
        ]:
            if allowed:
                actions.append((name, label, method))
        return actions

    @api.model
    def gs25_workspace_operate(self, kind, record_id, key, values=None):
        if kind == "case" and isinstance(key, str) and key.startswith("case_"):
            record = self._gs25_workspace_record(kind, record_id)
            if not isinstance(values, dict) or type(values.get("id")) is not int:
                raise AccessError(_("Dòng ngoại lệ không hợp lệ."))
            line = self.env["gs25.receiving.exception.line"].search([
                ("id", "=", values["id"]), ("exception_id", "=", record.id), ("revision", "=", record.revision),
            ], limit=1)
            if not line:
                raise AccessError(_("Dòng không thuộc phiên ngoại lệ hiện tại."))
            for name, _label, method in self._gs25_workspace_case_line_actions(line):
                if name == key:
                    action = method()
                    action["target"] = "new"
                    action.setdefault("views", [(False, view) for view in action.get("view_mode", "form").split(",")])
                    return {"wizard": action}
            raise AccessError(_("Thao tác không phù hợp với quyền hiện tại."))
        if kind == "receipt" and key == "preview_shelf":
            record = self._gs25_workspace_record(kind, record_id)
            if not isinstance(values, dict) or type(values.get("id")) is not int:
                raise AccessError(_("Định mức kệ không hợp lệ."))
            action = record.action_gs25_need_after_storage()
            rule = self.env["gs25.receiving.shelf.rule"].search(
                Domain(action["domain"]) & Domain("id", "=", values["id"]), limit=1,
            )
            if not rule or not rule.can_create_shelf:
                raise AccessError(_("Chưa có nhu cầu hoặc tồn đủ điều kiện để chuyển lên kệ."))
            return {"wizard": rule.with_context(**action["context"]).action_gs25_preview_shelf()}
        return super().gs25_workspace_operate(kind, record_id, key, values)
