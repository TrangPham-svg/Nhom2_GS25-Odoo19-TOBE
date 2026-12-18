from collections import defaultdict

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.fields import Domain
from odoo.tools.misc import format_datetime


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _gs25_workspace_features(self, kind, record):
        features = super()._gs25_workspace_features(kind, record)
        return features + ["receiving_lines"] if kind == "receipt" else features

    def _gs25_workspace_operations(self, kind, record):
        if kind != "receipt":
            return super()._gs25_workspace_operations(kind, record)
        if record.state in ("done", "cancel"):
            return []
        state = record.gs25_receiving_state
        actions = {
            "waiting": [("start_receipt", _("Bắt đầu tiếp nhận"), record.action_gs25_start_receiving)],
            "counting": [("confirm_count", _("Xác nhận kiểm đếm"), record.action_gs25_confirm_count)],
            "quality": [
                ("prepare_quality", _("Lập các dòng QC"), record.action_gs25_prepare_quality),
                ("confirm_quality", _("Xác nhận QC"), record.action_gs25_confirm_quality),
            ],
        }.get(state, [])
        if state == "quality":
            if not record.gs25_gw_can_prepare_quality:
                actions = [action for action in actions if action[0] != "prepare_quality"]
            if record.gs25_count_state != "confirmed" or not record.gs25_gw_quality_complete:
                actions = [action for action in actions if action[0] != "confirm_quality"]
        if record.gs25_can_add_count_video:
            actions.append(("count_video", _("Thêm video kiểm đếm"), record.action_gs25_add_count_video))
        if state == "waiting" and not record.gs25_dispatch_ready:
            actions = []
        if self.env.user.has_group("gs25_receiving.group_receiving_manager"):
            if record.gs25_count_state == "confirmed" and state in ("quality", "ready"):
                actions.append(("recount", _("Yêu cầu kiểm đếm lại"), record.action_gs25_request_recount))
            if record.gs25_quality_state == "confirmed" and state == "ready":
                actions.append(("recheck", _("Yêu cầu kiểm tra QC lại"), record.action_gs25_request_qc_recheck))
        return actions

    def _gs25_workspace_operation_info(self, kind, record):
        commands = super()._gs25_workspace_operation_info(kind, record)
        if (kind == "receipt" and record.gs25_receiving_state == "quality"
                and record.state not in ("done", "cancel") and not record.gs25_gw_quality_complete
                and self._gs25_workspace_quality_to_review(record)):
            commands.insert(0, {"key": "open_pending_quality", "label": _("Mở lô cần QC")})
        return commands

    def _gs25_receipt_stitch(self, record, links, operations):
        counts = self._gs25_workspace_receiving_rows(record, "count")
        quality = self._gs25_workspace_receiving_rows(record, "quality")
        counted = counts.filtered("is_counted")
        discrepancies = counted.filtered(lambda row: row.result not in ("matched", "pending"))
        checked = quality.filtered("checked_at")
        failed = quality.filtered("failed_qty")
        pending = quality.filtered("verification_qty")
        stage = record.gs25_receiving_state
        products = record.move_ids.filtered(lambda row: row.state != "cancel").product_id | counts.actual_product_id
        documents = [self._gs25_receipt_stitch_link(link) for link in links]
        source = record.gs25_dispatch_ids.filtered(lambda picking: any(
            link["kind"] == "source_dispatch" and link["id"] == picking.id for link in links
        ))
        handover = max(filter(None, source.mapped("gs25_dispatch_handed_at")), default=False)
        exported = max(filter(None, source.mapped("date_done")), default=False)
        store = [link for link in documents if link["role"] == "store"]
        waiting = stage == "waiting" and not record.gs25_dispatch_ready
        stamp = lambda date: format_datetime(self.env, date, dt_format="short") if date else None
        task = operations[0]["label"] if operations else (
            _("Đối chiếu nguồn bàn giao") if waiting else _("Theo dõi chứng từ và ngoại lệ")
        )
        conditions = {
            "waiting": _("Còn chứng từ DW chưa đủ điều kiện tiếp nhận.") if waiting
                       else _("Đối chiếu hàng thực tế trước khi bắt đầu tiếp nhận."),
            "counting": _("Còn %s dòng chưa xác nhận thực đếm.", len(counts - counted)) if counts != counted
                        else _("Đối chiếu các dòng chênh lệch trước khi xác nhận phiên."),
            "quality": _("Đủ lượng và căn cứ theo từng lô trước khi chốt QC. Nháp QC chưa phải kết quả đã chốt."),
            "ready": _("Đối chiếu lượng đạt, giữ vật lý và đủ căn cứ cách ly trước khi ghi NVT/IN."),
            "stock_pending": _("NVT/IN đã ghi nhận. Xác nhận NVT/STOR riêng cho phần hàng đạt."),
            "completed": _("Đối chiếu các chứng từ đã ghi nhận và tiếp tục theo dõi ngoại lệ còn mở."),
        }
        quantities = defaultdict(lambda: defaultdict(float))
        for line in counted:
            quantities[(line.uom_id.id, line.uom_id.name)]["counted"] += line.counted_qty
        for line in counts:
            quantities[(line.expected_uom_id.id, line.expected_uom_id.name)]["shipped"] += line.shipped_qty
        for line in quality:
            values = quantities[(line.uom_id.id, line.uom_id.name)]
            for key, field in (
                ("accepted", "accepted_qty"), ("failed", "failed_qty"), ("pending", "verification_qty"),
                ("stock", "gs25_sale_qty"), ("quarantine", "gs25_quarantine_qty"), ("unposted", "gs25_unposted_qty"),
            ):
                values[key] += line[field]
        case_ids = [link["id"] for link in links if link["kind"] == "case"]
        cases = self.env["gs25.receiving.exception"].browse(case_ids).filtered(
            lambda case: case.kind == "kd" and not case.stale
        )
        holds = self.env["gs25.receiving.exception.line"]
        if cases and holds.has_access("read"):
            holds = holds.search([("exception_id", "in", cases.ids), ("isolated_qty", ">", 0)])
            for line in holds.filtered(lambda line: line.revision == line.exception_id.revision):
                quantities[(line.uom_id.id, line.uom_id.name)]["physical"] += line.isolated_qty
        units = [{"id": unit_id, "label": label, **values}
                 for (unit_id, label), values in sorted(quantities.items())]
        qc_total = len(quality) if record.gs25_count_state == "confirmed" else None
        return {
            "stage": stage, "waiting": waiting, "received": bool(record.gs25_received_at),
            "count_confirmed": record.gs25_count_state == "confirmed", "quality_confirmed": record.gs25_quality_state == "confirmed",
            "posted": bool(record.gs25_inventory_posted_at), "stored": bool(store) and all(item["done"] for item in store),
            "facts": [
                {"label": _("Kho gửi"), "value": source[:1].picking_type_id.warehouse_id.name},
                {"label": _("Cửa hàng nhận"), "value": record.picking_type_id.warehouse_id.name},
                {"label": _("Người tiếp nhận"), "value": record.gs25_received_by.name or record.user_id.name},
                {"label": _("Dự kiến"), "value": stamp(record.scheduled_date)},
                {"label": _("Bàn giao thực tế"), "value": stamp(handover)},
            ],
            "metrics": [
                {"label": _("Số SKU"), "value": len(products)},
                {"label": _("Dòng kiểm đếm"), "value": len(counts) if counts or record.gs25_received_at else None},
                {"label": _("Đã xác nhận thực đếm"), "value": len(counted), "total": len(counts) if counts else None},
                {"label": _("Đã chốt QC"), "value": len(checked), "total": qc_total},
                {"label": _("Dòng chênh lệch đếm"), "value": len(discrepancies), "tone": "warning"},
                {"label": _("Dòng QC cần xử lý"), "value": len(failed | pending), "tone": "warning"},
            ],
            "events": [
                {"label": _("Xuất từ DW"), "date": stamp(exported), "actor": None},
                {"label": _("Bàn giao cửa hàng"), "date": stamp(handover), "actor": None},
                {"label": _("Tiếp nhận tại NVT"), "date": stamp(record.gs25_received_at), "actor": record.gs25_received_by.name},
                {"label": _("Ghi nhận NVT/IN"), "date": stamp(record.gs25_inventory_posted_at), "actor": record.gs25_inventory_posted_by.name},
            ],
            "next": task, "condition": conditions.get(stage, _("Đối chiếu chứng từ hiện có.")),
            "operator": record.gs25_received_by.name or record.user_id.name or _("Cửa hàng nhận"),
            "documents": documents, "units": units, "count_revision": record.gs25_count_revision,
            "quality_revision": record.gs25_quality_revision, "failed_lines": len(failed), "pending_lines": len(pending),
        }

    def _gs25_receipt_stitch_link(self, link):
        kind = link["kind"]
        model = {"proposal": "gs25.replenishment.proposal", "case": "gs25.receiving.exception"}.get(kind, self._name)
        item = self.env[model].browse(link["id"])
        role, label = kind, _("Chứng từ")
        if kind == "proposal":
            label = _("Đề xuất nguồn")
        elif kind == "source_dispatch":
            label = _("Phiếu xuất kho tổng")
        elif kind == "case":
            label = _("Hồ sơ SL") if item.kind == "sl" else _("Hồ sơ KĐ")
        elif kind == "transfer":
            role = item.gs25_inventory_destination or "shelf"
            label = {"store": _("Lưu kho"), "quarantine": _("Cách ly trên hệ thống"),
                     "shelf": _("Bổ sung lên kệ")}[role]
        return dict(link, role=role, label=label, status=self._gs25_workspace_status(kind, item),
                    done=item.state in ("done", "closed", "ordered"))

    def _gs25_workspace_quality_to_review(self, record):
        checks = self._gs25_workspace_receiving_rows(record, "quality")
        now = fields.Datetime.now()
        pending = checks.browse()
        for count, lines in checks.grouped("count_line_id").items():
            total = sum(line.accepted_qty + line.rejected_qty for line in lines)
            if count.uom_id.compare(total, count.counted_qty):
                pending |= lines
            else:
                pending |= lines.filtered(lambda line: not line._gs25_quality_ready_to_confirm(now))
        return pending.filtered(lambda line: line.can_edit and line.has_access("write")).sorted("id")

    def _gs25_workspace_receiving_rows(self, record, tab, row_id=None):
        if tab == "count":
            model = self.env["gs25.receiving.count.line"]
            domain = Domain("revision", "=", record.gs25_count_revision)
        elif tab == "quality":
            model = self.env["gs25.receiving.quality.line"]
            domain = Domain("revision", "=", record.gs25_quality_revision) & Domain(
                "count_line_id.revision", "=", record.gs25_count_revision,
            )
        else:
            raise AccessError(_("Loại dòng không hợp lệ."))
        domain &= Domain("picking_id", "=", record.id)
        if row_id is not None:
            domain &= Domain("id", "=", row_id)
        return model.search(domain, order="id")

    @api.model
    def gs25_workspace_pending_line(self, record_id, tab, after=0):
        record = self._gs25_workspace_record("receipt", record_id)
        if type(after) is not int or after < 0:
            raise AccessError(_("Dòng không hợp lệ."))
        if tab == "quality":
            rows = self._gs25_workspace_quality_to_review(record).filtered(lambda line: line.id != after)
        else:
            rows = self._gs25_workspace_receiving_rows(record, tab).filtered(
                lambda line: not line.is_counted and line.can_edit
            )
        following = rows.filtered(lambda line: line.id > after)
        row = (following or rows)[:1]
        return self._gs25_workspace_row("receipt", tab, record, row) if row else False

    def _gs25_workspace_row(self, kind, tab, record, row):
        result = super()._gs25_workspace_row(kind, tab, record, row)
        if kind != "receipt" or tab not in ("count", "quality"):
            return result
        if tab == "count":
            fields = [
                {"name": "counted_qty", "label": _("Lượng thực đếm"), "type": "number", "value": row.counted_qty},
                {"name": "note", "label": _("Ghi chú kiểm đếm"), "type": "text", "value": row.note or ""},
                {"name": "is_counted", "label": _("Đã kiểm đếm, kể cả khi lượng bằng 0"),
                 "type": "boolean", "value": row.is_counted},
            ]
            source_expiry = row.source_expiration
            facts = [_("Đơn vị: %s", row.uom_id.name)]
        else:
            fields = []
            for name in ("lot_check", "packaging", "seal", "condition", "storage"):
                field = row._fields[name]
                fields.append({
                    "name": name, "label": field.string, "type": "select", "value": row[name] or "",
                    "choices": field._description_selection(self.env),
                })
            fields.extend({
                "name": name, "label": row._fields[name].string, "type": "number", "value": row[name],
            } for name in ("accepted_qty", "failed_qty", "verification_qty"))
            fields += [
                {"name": "observed_lot", "label": _("Mã lô thực tế"), "type": "text", "value": row.observed_lot or ""},
                {"name": "note", "label": _("Ghi chú"), "type": "text", "value": row.note or ""},
            ]
            source_expiry = row.count_line_id.source_expiration
            facts = [
                _("Lô nguồn: %s", row.lot_id.name or "—"), _("Thực đếm: %s %s", row.counted_qty, row.uom_id.name),
                _("Ngưỡng HSD: %s", row.gs25_gw_threshold),
                _("HSD trên lô: %s", format_datetime(self.env, row.lot_id.expiration_date)
                  if row.lot_id.expiration_date else "—"),
            ]
        product = row.actual_product_id if tab == "count" else row.product_id
        date = source_expiry if tab == "count" else row.lot_id.expiration_date or source_expiry
        common = {
            "product": product.name, "code": product.default_code, "barcode": product.barcode,
            "uom": row.uom_id.name, "lot": (row.source_lot_id.name if tab == "count" else row.lot_id.name or row.observed_lot),
            "expiry": format_datetime(self.env, date, dt_format="short") if date else None,
            "counted": row.counted_qty if tab == "quality" or row.is_counted else None,
        }
        if tab == "count":
            tone = "done" if row.result == "matched" else "warning" if row.is_counted else ""
            common.update({
                "shipped": row.shipped_qty, "shipped_uom": row.expected_uom_id.name,
                "delta": row.difference_qty if row.is_counted and row.result != "wrong" else None,
                "status": result["cells"][-1], "tone": tone, "confirmed": row.is_counted,
                "saved_qty": row.counted_qty if row.is_counted or row.counted_qty else None,
                "rounding": row.uom_id.rounding, "same_uom": row.expected_uom_id == row.uom_id,
                "note": row.note or "", "result": row.result,
            })
        else:
            tone = "warning" if row.failed_qty or row.verification_qty else "done" if row.checked_at else ""
            common.update({
                "accepted": result["cells"][3], "failed": result["cells"][4], "pending": result["cells"][5],
                "status": row.gs25_gw_quality_progress, "tone": tone,
            })
        result["receipt_line"] = common
        if product.barcode:
            facts.append(_("Barcode: %s", product.barcode))
        facts.append(_("HSD nguồn: %s", format_datetime(self.env, source_expiry) if source_expiry else "—"))
        if row.can_edit and row.has_access("write"):
            result["editor"] = {
                "key": "save_" + tab, "label": _("Ghi kiểm đếm") if tab == "count" else _("Kiểm tra chất lượng"),
                "fields": fields, "row_id": row.id, "revision": [row.revision, str(row.write_date)],
                "facts": facts, "identity": row.display_name,
            }
            if tab == "count":
                result["editor"]["count_line"] = common
            if tab == "quality":
                result["editor"]["quality"] = {"counted": row.counted_qty, "rounding": row.uom_id.rounding}
        return result

    @api.model
    def gs25_workspace_operate(self, kind, record_id, key, values=None):
        if kind != "receipt" or key not in ("save_count", "save_quality", "quality_evidence"):
            return super().gs25_workspace_operate(kind, record_id, key, values)
        record = self._gs25_workspace_record(kind, record_id)
        tab = "count" if key == "save_count" else "quality"
        if not isinstance(values, dict) or type(values.get("id")) is not int:
            raise ValidationError(_("Dòng tiếp nhận không hợp lệ."))
        record._gs25_lock_receiving()
        line = self._gs25_workspace_receiving_rows(record, tab, values["id"])
        if not line or not line.can_edit or [line.revision, str(line.write_date)] != values.get("revision"):
            raise ValidationError(_("Dòng hoặc phiên đã thay đổi. Tải lại trước khi lưu."))
        changes = {name: value for name, value in values.items() if name not in ("id", "revision")}
        if tab == "count":
            allowed = {"is_counted", "counted_qty", "note"}
            if type(changes.get("is_counted")) is not bool:
                raise ValidationError(_("Cần xác nhận trạng thái đã đếm."))
        else:
            allowed = {"observed_lot", "lot_check", "packaging", "seal", "condition", "storage",
                       "accepted_qty", "failed_qty", "verification_qty", "note"}
            changes = {name: False if value == "" else value for name, value in changes.items()}
        if changes.keys() - allowed:
            raise AccessError(_("Trường không được phép sửa trên dòng."))
        if changes:
            line.write(changes)
        if key == "quality_evidence":
            return {"wizard": line.action_gs25_gw_open_line()}
        return {}
