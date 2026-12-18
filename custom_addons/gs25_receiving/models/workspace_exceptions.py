from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.fields import Domain
from odoo.tools import format_datetime

from .exception_resolution import CASE_PLAN_STATES, EVENT_LABELS, WORKFLOW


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

    def _gs25_case_stitch(self, case):
        def date(value):
            return format_datetime(self.env, fields.Datetime.to_datetime(value)) if value else False

        lines = self.env["gs25.receiving.exception.line"].search([
            ("exception_id", "=", case.id), ("revision", "=", case.revision),
        ])
        units = {}
        for line in lines:
            unit = units.setdefault(line.uom_id.id, {
                "id": line.uom_id.id, "name": line.uom_id.name, "short": 0, "excess": 0,
                "other": 0, "failed": 0, "pending": 0, "held": 0, "posted": 0,
            })
            if line.kind == "quality":
                unit["failed" if line.hold_kind == "rejected" else "pending"] += line.quantity
            else:
                unit[{"shortage": "short", "excess": "excess"}.get(line.kind, "other")] += line.quantity
            unit["held"] += line.isolated_qty
            unit["posted"] += line.posted_isolation_qty

        steps = [
            (_("Lập hồ sơ"), ("draft", "supplement")),
            (_("Xác nhận"), ("submitted", "confirmed")),
            (_("DW xác minh"), ("sent_dw", "verifying", "awaiting_info")),
            (_("Thống nhất"), ("answered",)),
            (_("Thực hiện"), ("handling",)),
            (_("Đóng hồ sơ"), ("closed",)),
        ]
        current = next((index for index, (_label, states) in enumerate(steps) if case.state in states), -1)
        next_steps = {
            "draft": _("Đối chiếu dữ liệu nguồn và bổ sung lý do còn thiếu trước khi gửi."),
            "supplement": _("Cửa hàng bổ sung thông tin theo yêu cầu của quản lý."),
            "submitted": _("Cửa hàng trưởng kiểm tra và xác nhận hồ sơ."),
            "confirmed": _("Cửa hàng trưởng chuyển hồ sơ đến kho tổng."),
            "sent_dw": _("Kho tổng tiếp nhận hồ sơ để đối chiếu."),
            "verifying": _("Kho tổng xác minh nguyên nhân và phản hồi phương án."),
            "awaiting_info": _("Cửa hàng bổ sung thông tin theo yêu cầu của kho tổng."),
            "answered": _("Cửa hàng trưởng rà soát phản hồi và thống nhất phương án."),
            "handling": (_("Cửa hàng trưởng có thể xem xét đóng hồ sơ.") if case.ready_to_close
                         else _("Theo dõi kết quả và chứng từ thực hiện theo từng phương án.")),
            "closed": _("Tra cứu lịch sử xử lý và chứng từ thực hiện."),
            "cancelled": _("Tra cứu thông tin đã ghi nhận trước khi hủy."),
        }

        events = self.env["gs25.receiving.exception.event"]
        if events.has_access("read"):
            events = events.search([("case_id", "=", case.id)], order="create_date desc, id desc")
        history = [{"id": event.id, "label": _(EVENT_LABELS[event.operation]), "actor": event.actor_id.name,
                    "at": date(event.create_date), "note": event.note, "stamp": str(event.create_date)} for event in events]
        for index, entry in enumerate(reversed(case.submission_history or [])):
            actor = self.env["res.users"].browse(entry.get("user_id")).exists()
            history.append({
                "id": "submission-%s" % index, "label": _("Gửi quản lý · Phiên %s", entry.get("revision", "—")),
                "actor": actor.name if actor and actor.has_access("read") else False,
                "at": date(entry.get("date")), "stamp": entry.get("date") or "",
                "note": "\n".join(" · ".join(filter(None, (line.get("reason"), line.get("note"))))
                                  for line in entry.get("lines", []) if line.get("reason") or line.get("note")),
            })
        milestones = [
            (_("Xác nhận hồ sơ"), case.confirmed_at, case.confirmed_by),
            (_("Chuyển kho tổng"), case.forwarded_at, case.forwarded_by),
        ]
        for label, at, actor in milestones:
            if at and (at != case.forwarded_at or not events.filtered(lambda event: event.operation == "forward")):
                history.append({"id": label, "label": label, "actor": actor.name, "at": date(at), "stamp": str(at)})
        evidence = {}
        for line in case.line_ids.filtered(lambda row: row.has_access("read")):
            for attachment in self._gs25_case_line_evidence(line):
                item = evidence.setdefault(attachment["id"], attachment)
                item["products"] = sorted(set(item.get("products", [])) | {line.product_id.display_name})
        attachment_ids = set(events.evidence_ids.ids)
        for entry in case.submission_history or []:
            attachment_ids.update(entry.get("count_video_ids", []))
            attachment_ids.update(entry.get("qc_evidence_ids", []))
        for attachment in self._gs25_case_attachments(self.env["ir.attachment"].browse(sorted(attachment_ids)).exists()):
            evidence.setdefault(attachment["id"], attachment)

        plans = self.env["gs25.receiving.exception.plan"]
        can_read_plans = plans.has_access("read")
        if can_read_plans:
            plans = plans.search([("line_id.exception_id", "=", case.id)], order="id desc")
        sample = False
        if len(lines) == 1:
            line = lines
            sample = {
                "product": line.product_id.display_name, "lot": line.lot_id.name or line.observed_lot,
                "uom": line.uom_id.name, "qty": line.quantity, "accepted": line.accepted_qty,
                "received": line.counted_qty, "held": line.isolated_qty,
                "reason": " · ".join(filter(None, [line.reason, *line.quality_reason_ids.mapped("name")])),
            }
        return {
            "kind": case.kind, "state": case.state, "revision": case.revision,
            "steps": [{"label": label, "state": "done" if 0 <= index < current or case.state == "closed" else
                       "current" if index == current else "waiting"} for index, (label, _states) in enumerate(steps)],
            "next": (_("Dữ liệu nguồn đã thay đổi. Đối chiếu hồ sơ với phiên mới.") if case.stale
                     else next_steps.get(case.state, _("Đối chiếu hồ sơ và chứng từ hiện có."))),
            "facts": [
                {"label": _("Cửa hàng"), "value": case.store_warehouse_id.name},
                {"label": _("Kho tổng"), "value": case.central_warehouse_id.name},
                {"label": _("Người phụ trách hồ sơ"), "value": case.owner_id.name},
                {"label": _("Gửi lần đầu"), "value": date(case.first_submitted_at)},
                {"label": _("Hạn phản hồi"), "value": date(case.response_due_at)},
                {"label": _("Hạn xử lý"), "value": date(case.resolution_due_at)},
                {"label": _("Đóng lúc"), "value": date(case.closed_at)},
            ],
            "notice": case.cancel_reason or case.supplement_request,
            "overdue": case.overdue,
            "operator": {
                "draft": case.owner_id.name, "supplement": case.owner_id.name,
                "awaiting_info": case.owner_id.name, "submitted": _("Cửa hàng trưởng"),
                "confirmed": _("Cửa hàng trưởng"), "sent_dw": _("Kho tổng"),
                "verifying": _("Kho tổng"), "answered": _("Cửa hàng trưởng"),
                "handling": _("Cửa hàng và kho tổng theo phương án"),
            }.get(case.state),
            "can_add_evidence": any(line.can_edit for line in lines),

            "count": len(lines), "products": len(lines.product_id), "units": list(units.values()), "sample": sample,
            "can_open_plans": can_read_plans and case.state in CASE_PLAN_STATES,
            "plans": [self._gs25_case_stitch_plan(plan) for plan in plans],
            "evidence": list(evidence.values()),
            "history": sorted(history, key=lambda item: item["stamp"], reverse=True),
        }

    def _gs25_case_stitch_plan(self, plan):
        docs = plan.execution_picking_id | plan.replacement_receipt_id
        documents = [{
            "id": doc.id, "model": doc._name, "title": doc.name,
            "role": _("Chuyến thay thế") if doc == plan.replacement_receipt_id else _("Thực hiện kho"),
            "status": dict(doc._fields["state"]._description_selection(self.env)).get(doc.state),
        } for doc in docs if doc.has_access("read")]
        scrap = plan.execution_scrap_id
        if scrap and scrap.has_access("read"):
            documents.append({
                "id": scrap.id, "model": scrap._name, "title": scrap.display_name,
                "role": _("Tiêu hủy"), "status": dict(scrap._fields["state"]._description_selection(self.env)).get(scrap.state),
            })
        at = plan.executed_at or plan.started_at
        return {
            "id": plan.id, "title": plan.display_name, "product": plan.product_id.display_name,
            "lot": plan.lot_id.name, "state": dict(plan._fields["state"]._description_selection(self.env))[plan.state],
            "qty": plan.quantity, "done": plan.executed_qty, "remaining": plan.remaining_plan_qty,
            "uom": plan.uom_id.name, "note": plan.note, "at": format_datetime(self.env, at) if at else False,
            "documents": documents, "agreed_by": plan.agreed_by.name,
            "owner": plan.execution_picking_id.user_id.name if plan.execution_picking_id.has_access("read") else False,
            "guidance": plan.execution_guidance,
        }

    @api.model
    def gs25_workspace_case_plan_action(self, case_id, plan_id):
        case = self._gs25_workspace_record("case", case_id)
        if type(plan_id) is not int or plan_id <= 0:
            raise AccessError(_("Phương án không khả dụng."))
        plan = self.env["gs25.receiving.exception.plan"].search([
            ("id", "=", plan_id), ("line_id.exception_id", "=", case.id),
        ], limit=1)
        if not plan:
            raise AccessError(_("Phương án không khả dụng."))
        return plan.action_open_resolution_detail()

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

    def _gs25_case_attachments(self, attachments):
        return [{
            "id": item.id, "name": item.name, "type": item.mimetype, "actor": item.create_uid.name,
            "at": format_datetime(self.env, item.create_date) if item.create_date else False,
        } for item in attachments if item.has_access("read")]

    def _gs25_case_line_evidence(self, line):
        evidence = line.evidence_ids | line.isolation_evidence_ids
        if line.quality_line_id and line.quality_line_id.has_access("read"):
            evidence |= line.source_evidence_ids
        return self._gs25_case_attachments(evidence)

    def _gs25_workspace_case_lines(self, case, page, query, filter_key):
        model = self.env["gs25.receiving.exception.line"]
        filters = {
            "all": Domain.TRUE,
            "planned": Domain("plan_ids", "!=", False),
        }
        if case.kind == "kd":
            filters.update({
                "rejected": Domain("hold_kind", "=", "rejected"),
                "verify": Domain("hold_kind", "=", "verify"),
                "physical": Domain("isolated_qty", ">", 0),
                "posted": Domain("stock_isolation_state", "=", "done"),
            })
        else:
            filters.update({kind: Domain("kind", "=", kind) for kind in ("shortage", "excess", "wrong", "extra")})
        if filter_key not in filters:
            raise AccessError(_("Bộ lọc ngoại lệ không hợp lệ."))
        domain = Domain("exception_id", "=", case.id) & Domain("revision", "=", case.revision)
        lines, total, page = self._gs25_workspace_search(
            model, domain & filters[filter_key],
            ["product_id.name", "product_id.default_code", "lot_id.name", "observed_lot"], page, query,
        )
        rows = []
        for line in lines:
            label = dict(line._fields["kind"]._description_selection(self.env)).get(line.kind)
            if case.kind == "kd":
                label = _("Không đạt QC") if line.hold_kind == "rejected" else _("Chờ xác minh")
            product = line.product_id
            lot = line.lot_id.name or line.observed_lot
            unit = line.uom_id.name
            if case.kind == "kd":
                values = [line.counted_qty, line.accepted_qty,
                          line.quantity if line.hold_kind == "rejected" else 0,
                          line.quantity if line.hold_kind == "verify" else 0,
                          line.isolated_qty, line.posted_isolation_qty]
            else:
                values = ["%s %s" % (line.shipped_qty, line.expected_uom_id.name) if line.expected_uom_id else "—",
                          line.counted_qty, line.quantity if line.kind == "shortage" else 0,
                          line.quantity if line.kind == "excess" else 0,
                          line.quantity if line.kind in ("wrong", "extra") else 0]
            names = ([_("Thực nhận"), _("Đạt QC nguồn"), _("Không đạt"), _("Chờ xác minh"),
                      _("Giữ vật lý"), _("Cách ly Odoo")] if case.kind == "kd" else
                     [_("DW giao"), _("Thực đếm"), _("Thiếu"), _("Thừa"), _("Sai hoặc ngoài DS")])
            menu = [{"key": key, "label": title} for key, title, _method in self._gs25_workspace_case_line_actions(line)]
            rows.append({"id": line.id, "cells": [
                "\n".join(filter(None, [product.name, product.default_code])), lot or "—", label, unit, *values,
            ], "editor": {
                "key": "case_line", "label": _("Dòng ngoại lệ"), "row_id": line.id, "menu": menu,
                "case_line": {
                    "product": product.name, "code": product.default_code, "lot": lot, "uom": unit, "kind": label,
                    "expiry": format_datetime(self.env, line.expiration_snapshot) if line.expiration_snapshot else False,
                    "values": [{"label": name, "value": value} for name, value in zip(names, values)],
                    "reason": " · ".join(filter(None, [line.reason, *line.quality_reason_ids.mapped("name")])),
                    "notes": [note for note in (line.source_note, line.note, line.isolated_note) if note],
                    "files": self._gs25_case_line_evidence(line),
                    "physical_state": dict(line._fields["stock_isolation_state"]._description_selection(self.env)).get(
                        line.stock_isolation_state) if case.kind == "kd" else False,
                },
            }})
        columns = [_("Sản phẩm"), _("Lô"), _("Loại"), _("ĐVT")]
        columns += ([_("Thực nhận"), _("Đạt QC nguồn"), _("Không đạt"), _("Chờ xác minh"),
                     _("Giữ vật lý"), _("Cách ly Odoo")] if case.kind == "kd" else
                    [_("DW giao"), _("Thực đếm"), _("Thiếu"), _("Thừa"), _("Sai hoặc ngoài DS")])
        return self._gs25_workspace_page(columns, rows, total, page)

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
