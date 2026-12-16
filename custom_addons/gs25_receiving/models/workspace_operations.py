from math import isfinite

from odoo import _, api, models
from odoo.exceptions import AccessError, ValidationError


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _gs25_workspace_dispatch_operations(self, picking):
        if (not picking.gs25_dispatch_operator or not picking.has_access("write")
                or picking.state in ("cancel", "done")):
            return []
        if not picking.gs25_dispatch_received_at:
            return [("receive_dispatch", _("Tiếp nhận yêu cầu"), picking.action_gs25_receive_dispatch)]
        actions = [
            ("check_dispatch", _("Kiểm tra checklist"), picking.action_gs25_check_dispatch),
            ("reserve_dispatch", _("Soạn lại theo FEFO"), picking.action_gs25_reserve_dispatch),
        ]
        if picking.gs25_dispatch_checked_at:
            actions.insert(0, ("validate_dispatch", _("Xác nhận bàn giao"), picking.button_validate))
        return actions

    def _gs25_workspace_features(self, kind, record):
        return []

    def _gs25_workspace_operations(self, kind, record):
        return self._gs25_workspace_dispatch_operations(record) if kind == "dispatch" else []

    def _gs25_workspace_operation_info(self, kind, record):
        commands = []
        for key, label, _method in self._gs25_workspace_operations(kind, record):
            command = {"key": key, "label": label, "operation": True}
            if key == "check_dispatch":
                command["fields"] = [
                    {"name": name, "label": record._fields[name].string, "type": "boolean", "value": record[name]}
                    for name in ("gs25_check_items", "gs25_check_lots", "gs25_check_packaging", "gs25_check_ready")
                    if name != "gs25_check_lots" or record.gs25_dispatch_needs_lots
                ]
            commands.append(command)
        return commands

    @api.model
    def gs25_workspace_operate(self, kind, record_id, key, values=None):
        record = self._gs25_workspace_record(kind, record_id)
        if key == "dispatch_quantity" and kind == "dispatch":
            record._gs25_open_dispatch()
            if not record.gs25_dispatch_received_at:
                raise AccessError(_("Hãy tiếp nhận yêu cầu trước khi sửa hàng soạn."))
            if not isinstance(values, dict) or set(values) != {"id", "revision", "quantity"}:
                raise ValidationError(_("Dòng soạn hàng không hợp lệ."))
            quantity = values["quantity"]
            if type(values["id"]) is not int or type(quantity) not in (float, int) or not isfinite(quantity) or quantity < 0:
                raise ValidationError(_("Nhập lượng soạn hợp lệ."))
            line = self.env["stock.move.line"].search([("picking_id", "=", record.id), ("id", "=", values["id"])])
            self.env["stock.warehouse"]._gs25_lock_stock_rows(line, exclusive=True)
            if not line or str(line.write_date) != values["revision"]:
                raise ValidationError(_("Dòng soạn đã thay đổi. Tải lại trước khi lưu."))
            line.write({"quantity": quantity})
            return {}
        for action_key, _label, method in self._gs25_workspace_operations(kind, record):
            if action_key != key:
                continue
            if key == "check_dispatch":
                command = next(item for item in self._gs25_workspace_operation_info(kind, record) if item["key"] == key)
                names = {field["name"] for field in command["fields"]}
                if not isinstance(values, dict) or set(values) != names or any(type(v) is not bool for v in values.values()):
                    raise ValidationError(_("Checklist không hợp lệ."))
                record.write(values)
            result = method()
            if isinstance(result, dict) and result.get("target") == "new":
                result.setdefault("views", [(False, "form")])
                return {"wizard": result}
            return {}
        raise AccessError(_("Bạn không có quyền thực hiện thao tác này ở bước hiện tại."))

    def _gs25_workspace_row(self, kind, tab, record, row):
        result = {"id": row.id, "cells": self._gs25_workspace_cells(tab, row)}
        if kind == "dispatch" and tab == "moves" and record.gs25_dispatch_received_at \
                and record.state not in ("done", "cancel") and row.has_access("write"):
            result["editor"] = {
                "key": "dispatch_quantity", "label": _("Ghi lượng soạn"), "fields": [
                    {"name": "quantity", "label": _("Lượng đã soạn"), "type": "number", "value": row.quantity},
                ],
                "row_id": row.id, "revision": str(row.write_date),
            }
        return result
