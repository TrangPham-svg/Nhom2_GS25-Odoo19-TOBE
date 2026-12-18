from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.fields import Domain
from odoo.tools.misc import format_datetime


RP_USER = "gs25_replenishment.group_gs25_replenishment_user"
RP_MANAGER = "gs25_replenishment.group_gs25_replenishment_manager"
DW_USER = "gs25_replenishment.group_gs25_replenishment_central"
RC_USER = "gs25_receiving.group_receiving_user"
RC_MANAGER = "gs25_receiving.group_receiving_manager"
DW_CASES = "gs25_receiving.group_receiving_warehouse"

PROPOSAL = "gs25.replenishment.proposal"
PICKING = "stock.picking"
CASE = "gs25.receiving.exception"
COUNT = "gs25.receiving.count.line"
QUALITY = "gs25.receiving.quality.line"


class StockPicking(models.Model):
    _inherit = "stock.picking"

    gs25_can_show_dispatch_document = fields.Boolean(
        compute="_compute_gs25_can_show_dispatch_document", compute_sudo=False,
    )

    @api.depends("gs25_proposal_id.state", "picking_type_id", "location_dest_id.usage", "company_id")
    @api.depends_context("uid", "company")
    def _compute_gs25_can_show_dispatch_document(self):
        self.gs25_can_show_dispatch_document = False
        try:
            model, scope = self._gs25_workspace_scope("dispatch")
        except AccessError:
            return
        allowed_ids = set(model.search(scope & Domain("id", "in", self.ids)).ids)
        for picking in self:
            picking.gs25_can_show_dispatch_document = picking.id in allowed_ids

    gs25_can_show_source_dispatch_document = fields.Boolean(
        compute="_compute_gs25_can_show_source_dispatch_document", compute_sudo=False,
    )

    @api.depends("gs25_proposal_id.state", "picking_type_id", "location_dest_id.usage", "company_id")
    @api.depends_context("uid", "company")
    def _compute_gs25_can_show_source_dispatch_document(self):
        self.gs25_can_show_source_dispatch_document = False
        try:
            model, scope = self._gs25_workspace_scope("source_dispatch")
        except AccessError:
            return
        allowed_ids = set(model.search(scope & Domain("id", "in", self.ids)).ids)
        for picking in self:
            picking.gs25_can_show_source_dispatch_document = picking.id in allowed_ids

    @api.model
    def gs25_workspace_detail(self, kind, record_id):
        record = self._gs25_workspace_record(kind, record_id)
        title = self._gs25_workspace_name(kind, record)
        tabs = [{"key": "overview", "label": _("Tổng quan")}]
        steps = []
        replenishment = {}
        progress = []
        discrepancy_count = 0
        features = self._gs25_workspace_features(kind, record)
        if kind == "receipt":
            tabs.extend([
                {"key": "count", "label": _("Kiểm đếm")},
                {"key": "quality", "label": _("Chất lượng")},
                {"key": "cases", "label": _("Ngoại lệ")},
                {"key": "storage", "label": _("Nhập và lưu kho")},
                {"key": "documents", "label": _("Chứng từ")},
            ])
            steps, guidance = self._gs25_workspace_receipt_steps(record)
            progress, discrepancy_count = self._gs25_document_receipt_progress(record)
            if "shelf" in features:
                tabs.append({"key": "shelf", "label": _("Nhu cầu lên kệ")})
        elif kind == "proposal":
            replenishment = self._gs25_workspace_dx_info(record)
            tabs.extend([
                {"key": "products", "label": _("Sản phẩm")},
                {"key": "shipments", "label": _("Chứng từ cung ứng")},
            ])
            states = [
                ("draft", _("Nháp")), ("waiting", _("Chờ duyệt")),
                ("approved", _("Đã duyệt")), ("ordered", _("Đã đặt hàng")),
            ]
            steps = self._gs25_workspace_steps(states, record.state)
            guidance = {
                "draft": _("Kiểm tra số liệu và các dòng đề xuất trước khi gửi duyệt."),
                "waiting": _("Đề xuất đang chờ cửa hàng trưởng xử lý."),
                "approved": _("Kiểm tra điều kiện nguồn hàng và xác nhận đặt hàng."),
                "ordered": _("Xem chứng từ cung ứng thực tế của đề xuất."),
            }.get(record.state, _("Xem tình trạng trên đề xuất gốc."))
        elif kind in ("dispatch", "source_dispatch"):
            tabs.extend([
                {"key": "dispatch_plan", "label": _("Chuẩn bị hàng")},
                {"key": "handover", "label": _("Bàn giao")},
                {"key": "documents", "label": _("Chứng từ")},
            ])
            states = [
                ("request", _("Tiếp nhận yêu cầu")), ("preparing", _("Soạn hàng")),
                ("checked", _("Đã kiểm tra")), ("handed", _("Bàn giao")),
            ]
            steps = self._gs25_workspace_steps(states, record.gs25_dispatch_progress)
            guidance = (_("Tiếp nhận yêu cầu, soạn hàng và xác nhận theo checklist.") if record.state not in ("done", "cancel")
                        else _("Đối chiếu trạng thái và mốc bàn giao trên chứng từ xuất."))
        elif kind == "case":
            tabs += [{"key": key, "label": label} for key, label in [
                ("case_lines", _("Dòng ngoại lệ")), ("documents", _("Chứng từ")),
                ("case_evidence", _("Minh chứng")), ("case_plans", _("Phương án xử lý")),
                ("case_history", _("Lịch sử")),
            ]]
            guidance = ""
        else:
            guidance = _("Mở chứng từ kho để đối chiếu lượng và trạng thái.")
        facts = [{"label": _("Công ty"), "value": record.company_id.name}]
        if kind == "case" and record.owner_id:
            facts.append({"label": _("Phụ trách NVT"), "value": record.owner_id.name})
        if kind in ("receipt", "dispatch", "source_dispatch", "transfer") and record.scheduled_date:
            facts.append({"label": _("Lịch trên chứng từ"), "value": format_datetime(self.env, record.scheduled_date)})
        if kind in ("dispatch", "source_dispatch") and record.gs25_dispatch_handed_at:
            facts.append({"label": _("Mốc bàn giao"), "value": format_datetime(self.env, record.gs25_dispatch_handed_at)})
        operations = self._gs25_workspace_operation_info(kind, record)
        links = self._gs25_workspace_links(kind, record)
        is_dispatch = kind in ("dispatch", "source_dispatch")
        return {
            "id": record.id, "kind": kind, "title": title, "status": self._gs25_workspace_status(kind, record),
            "guidance": guidance, "tabs": tabs, "steps": steps, "facts": facts,
            "links": links,
            "case": self._gs25_case_stitch(record) if kind == "case" else None,
            "receipt": self._gs25_receipt_stitch(record, links, operations) if kind == "receipt" else None,
            "replenishment": replenishment,
            "dispatch": self._gs25_dispatch_view(record, kind, operations) if is_dispatch else None,
            "operations": operations,
            "features": features, "progress": progress, "discrepancy_count": discrepancy_count,
        }

    @api.model
    def gs25_workspace_table(self, kind, record_id, tab, page=0, query="", filter_key="all"):
        record = self._gs25_workspace_record(kind, record_id)
        if kind in ("dispatch", "source_dispatch") and tab == "dispatch_plan":
            return self._gs25_dispatch_plan(record, page, query, filter_key)
        if (kind == "proposal" and record.state == "ordered" and tab == "products"
                and filter_key in ("stored", "pending", "exceptions")):
            return self._gs25_workspace_dx_products(record, page, query, filter_key)
        if not isinstance(tab, str) or not isinstance(filter_key, str):
            raise AccessError(_("Bộ lọc hoặc nội dung không hợp lệ."))
        if kind == "case" and tab == "case_lines":
            return self._gs25_workspace_case_lines(record, page, query, filter_key)
        if filter_key not in ("all", "unprocessed", "counted", "matched", "shortage", "excess", "discrepancy"):
            raise AccessError(_("Bộ lọc hoặc nội dung không hợp lệ."))
        if kind == "proposal" and filter_key == "all":
            if tab == "products":
                return self._gs25_workspace_dx_products(record, page, query)
            if tab == "shipments":
                return self._gs25_workspace_dx_trips(record, page, query)
        if kind == "receipt" and tab == "shelf" and "shelf" in self._gs25_workspace_features(kind, record) and filter_key == "all":
            return self._gs25_workspace_shelf(record, page, query)
        key = (kind, tab)
        count_domain = Domain("picking_id", "=", record.id)
        tables = {}
        if kind in ("dispatch", "source_dispatch"):
            tables[(kind, "moves")] = (
                self.env["stock.move.line"], count_domain,
                ["product_id.name", "product_id.default_code", "product_id.barcode", "lot_id.name"],
                [_("Sản phẩm / mã / barcode"), _("Lô"), _("Hạn sử dụng"), _("Cần soạn · tổng sản phẩm"), _("Đã soạn · dòng lô"), _("Đơn vị")],
            )
        if kind == "receipt":
            current_count = Domain("revision", "=", record.gs25_count_revision)
            current_quality = Domain("revision", "=", record.gs25_quality_revision)
            count_filter = {
                "all": Domain.TRUE,
                "unprocessed": Domain("is_counted", "=", False),
                "counted": Domain("is_counted", "=", True),
                "matched": Domain("result", "=", "matched"),
                "shortage": Domain("result", "=", "shortage"),
                "excess": Domain("result", "=", "excess"),
                "discrepancy": Domain("is_counted", "=", True) & Domain("result", "not in", ["matched", "pending"]),
            }.get(filter_key)
            if count_filter is None:
                raise AccessError(_("Bộ lọc kiểm đếm không hợp lệ."))
            tables.update({
                ("receipt", "count"): (
                    self.env[COUNT], count_domain & current_count & count_filter,
                    ["actual_product_id.name", "actual_product_id.default_code", "actual_product_id.barcode", "source_lot_id.name"],
                    [_("Sản phẩm"), _("Lô"), _("Hạn sử dụng"), _("DW giao"), _("Thực đếm"), _("Tiến độ")],
                ),
                ("receipt", "quality"): (
                    self.env[QUALITY], count_domain & current_quality
                    & Domain("count_line_id.revision", "=", record.gs25_count_revision),
                    ["product_id.name", "product_id.default_code", "product_id.barcode", "lot_id.name", "observed_lot"],
                    [_("Sản phẩm"), _("Lô"), _("Thực đếm"), _("Đạt"), _("Không đạt"), _("Chờ xác minh"), _("Tiến độ")],
                ),
            })
        if key not in tables or (tab != "count" and filter_key != "all"):
            raise AccessError(_("Bảng dữ liệu không khả dụng trên chứng từ này."))
        model, domain, fields, columns = tables[key]
        rows, total, page = self._gs25_workspace_search(model, domain, fields, page, query)
        return self._gs25_workspace_page(
            columns, [self._gs25_workspace_row(kind, tab, record, row) for row in rows], total, page,
        )

    @api.model
    def gs25_workspace_open(self, kind, record_id):
        record = self._gs25_workspace_record(kind, record_id)
        action_xmlid, view_xmlid = {
            "proposal": ("gs25_replenishment.action_gs25_replenishment_proposals",
                         "gs25_replenishment.view_gs25_replenishment_proposal_form"),
            "dispatch": ("stock.action_picking_tree_all", "stock.view_picking_form"),
            "source_dispatch": ("stock.action_picking_tree_all", "stock.view_picking_form"),
            "receipt": ("gs25_receiving.action_receiving_picking", "gs25_receiving.view_receiving_picking_form"),
            "transfer": ("stock.action_picking_tree_all", "stock.view_picking_form"),
            "case": ("gs25_receiving.action_exception_sl" if kind == "case" and record.kind == "sl"
                     else "gs25_receiving.action_exception_kd", "gs25_receiving.view_exception_form"),
        }[kind]
        action = self.env["ir.actions.actions"]._for_xml_id(action_xmlid)
        view = self.env.ref(view_xmlid)
        action.update(res_id=record.id, views=[(view.id, "form")], view_mode="form")
        return action

    def _gs25_workspace_is_dw(self):
        user = self.env.user
        return user._gs25_inventory_role() == "dw" or (
            (user.has_group(DW_USER) or user.has_group(DW_CASES))
            and not (user.has_group(RP_USER) or user.has_group(RC_USER))
        )

    def _gs25_workspace_scope(self, kind):
        user = self.env.user
        dw = self._gs25_workspace_is_dw()
        receipt_scope = Domain("gs25_receipt_scope", "=", True)
        dispatch_scope = Domain.AND([
            Domain("gs25_proposal_id.state", "=", "ordered"),
            Domain("picking_type_code", "=", "outgoing"),
            Domain("picking_type_id.warehouse_id.gs25_central_scope", "=", True),
            Domain("location_dest_id.usage", "=", "transit"),
        ])
        scopes = {
            "proposal": (PROPOSAL, RP_USER, not dw, Domain("warehouse_id.gs25_store_scope", "=", True)),
            "dispatch": (PICKING, DW_USER, dw, dispatch_scope),
            "source_dispatch": (PICKING, RP_USER if user.has_group(RP_USER) else RC_USER, not dw, dispatch_scope),
            "receipt": (PICKING, RC_USER, not dw, receipt_scope),
            "transfer": (
                PICKING, RC_USER, not dw, Domain("gs25_inventory_receipt_id.gs25_receipt_scope", "=", True)
                | Domain("gs25_shelf_source_receipt_id.gs25_receipt_scope", "=", True),
            ),
            "case": (CASE, DW_CASES if dw else RC_USER, True,
                     Domain("forwarded_at", "!=", False) if dw
                     else Domain("picking_id.gs25_receipt_scope", "=", True)),
        }
        if not isinstance(kind, str) or kind not in scopes:
            raise AccessError(_("Loại chứng từ không hợp lệ."))
        model_name, group, available, domain = scopes[kind]
        model = self.env[model_name]
        if not available or not user.has_group(group) or not model.has_access("read"):
            raise AccessError(_("Bạn không có quyền mở loại chứng từ này."))
        return model, domain & Domain("company_id", "in", self.env.companies.ids)

    def _gs25_workspace_record(self, kind, record_id):
        if type(record_id) is not int or record_id <= 0:
            raise AccessError(_("Chứng từ không khả dụng trong phạm vi của bạn."))
        model, domain = self._gs25_workspace_scope(kind)
        record = model.search(domain & Domain("id", "=", record_id), limit=1)
        if not record:
            raise AccessError(_("Chứng từ không khả dụng trong phạm vi của bạn."))
        record.check_access("read")
        return record

    def _gs25_workspace_search(self, model, domain, query_fields, page, query):
        if type(page) is not int or page < 0 or not isinstance(query, str) or len(query) > 120:
            raise AccessError(_("Tham số danh sách không hợp lệ."))
        model.check_access("read")
        if query.strip():
            domain &= Domain.OR([Domain(field, "ilike", query.strip()) for field in query_fields])
        size = 25
        total = model.search_count(domain)
        page = min(page, max(0, (total - 1) // size))
        return model.search(domain, order="id desc", offset=page * size, limit=size), total, page

    def _gs25_workspace_page(self, columns, rows, total, page):
        return {"columns": columns, "rows": rows, "total": total, "page": page, "size": 25}

    def _gs25_workspace_name(self, kind, record):
        return record.display_name if kind == "proposal" else record.name

    def _gs25_workspace_status(self, kind, record):
        field_name = {
            "dispatch": "gs25_dispatch_progress", "source_dispatch": "gs25_dispatch_progress", "receipt": "gs25_receiving_state",
        }.get(kind, "state")
        if record._name == PICKING and record.state == "cancel":
            field_name = "state"
        options = dict(record._fields[field_name]._description_selection(self.env))
        return options.get(record[field_name]) or _("Xem chứng từ gốc")

    def _gs25_workspace_steps(self, states, current):
        keys = [key for key, _label in states]
        current_position = keys.index(current) if current in keys else -1
        return [
            {"label": label, "state": "current" if index == current_position
             else "done" if index < current_position else "waiting"}
            for index, (_key, label) in enumerate(states)
        ]

    def _gs25_document_receipt_progress(self, record):
        count = self.env[COUNT]
        quality = self.env[QUALITY]
        if not count.has_access("read") or not quality.has_access("read"):
            return [], 0
        source = Domain("picking_id", "=", record.id)
        count_scope = source & Domain("revision", "=", record.gs25_count_revision)
        counted = count_scope & Domain("is_counted", "=", True)
        count_total = count.search_count(count_scope)
        discrepancy_count = count.search_count(counted & Domain("result", "not in", ["matched", "pending"]))
        progress = [{"label": _("Kiểm đếm"), "completed": count.search_count(counted), "total": count_total}]
        quality_scope = source & Domain("revision", "=", record.gs25_quality_revision) & Domain(
            "count_line_id.revision", "=", record.gs25_count_revision,
        )
        if record.gs25_count_state != "confirmed":
            progress.append({"label": _("QC theo lô"), "note": _("Chờ chốt kiểm đếm để xác định số lô QC.")})
        else:
            checks = quality.search(quality_scope)
            measured = checks.filtered(lambda row: row.gs25_gw_quality_progress != _("Chưa kiểm"))
            progress.append({"label": _("QC theo lô"), "completed": len(measured), "total": len(checks)})
        return progress, discrepancy_count

    def _gs25_workspace_receipt_steps(self, record):
        states = [
            ("waiting", _("Tiếp nhận")), ("counting", _("Kiểm đếm")), ("quality", _("Chất lượng")),
            ("ready", _("Ghi nhận NVT/IN")), ("stock_pending", _("Lưu kho NVT/STOR")),
        ]
        stage = record.gs25_receiving_state
        steps = self._gs25_workspace_steps(states, stage)
        if stage == "completed":
            for step in steps:
                step["state"] = "done"
            stores = self.env[PICKING].search_count([
                ("gs25_inventory_receipt_id", "=", record.id), ("gs25_inventory_destination", "=", "store"),
                ("state", "=", "done"), ("company_id", "in", self.env.companies.ids),
            ], limit=1)
            if not stores:
                steps[-1] = {"label": _("Đối chiếu NVT/STOR liên quan"), "state": "waiting"}
        guidance = {
            "waiting": (_("Chỉ bắt đầu tiếp nhận sau khi đối chiếu hàng thực tế đến.") if record.gs25_dispatch_ready
                        else _("Chờ chứng từ kho tổng đủ điều kiện tiếp nhận.")),
            "counting": _("Ghi thực đếm từng dòng, kể cả lượng bằng 0, rồi xác nhận phiên."),
            "quality": _("Mở từng lô từ bảng Chất lượng. Chốt QC sau khi kiểm tra đủ lượng."),
            "ready": _("Đối chiếu phần đạt, phần cách ly và phần chưa đủ căn cứ trước khi ghi nhập."),
            "stock_pending": _("Đối chiếu chứng từ NVT/STOR và xác nhận lưu kho phần hàng đạt."),
            "completed": _("Đối chiếu chứng từ kho và ngoại lệ trong phạm vi được xem."),
        }.get(stage) or _("Mở chứng từ gốc để xem trạng thái.")
        return steps, guidance

    def _gs25_workspace_links(self, kind, record):
        dw = self._gs25_workspace_is_dw()
        candidates = {}
        if kind == "proposal":
            candidates = {"receipt": record.picking_ids.ids, "source_dispatch": record.picking_ids.ids}
        elif kind == "receipt":
            candidates = {
                "proposal": record.gs25_proposal_id.ids,
                "source_dispatch": record.gs25_dispatch_ids.ids,
                "transfer": record.gs25_inventory_transfer_ids.ids + self.search([
                    ("gs25_shelf_source_receipt_id", "=", record.id), ("company_id", "=", record.company_id.id),
                ]).ids,
                "case": record.gs25_exception_ids.ids,
            }
        elif kind == "case":
            receipt = record.picking_id
            candidates = {
                "proposal": record.proposal_id.ids,
                "dispatch" if dw else "source_dispatch": record.dispatch_ids.ids,
            }
            if receipt.has_access("read"):
                candidates.update({
                    "receipt": receipt.ids,
                    "case": (receipt.gs25_exception_ids - record).ids,
                    "transfer": receipt.gs25_inventory_transfer_ids.ids + self.search([
                        ("gs25_shelf_source_receipt_id", "=", receipt.id),
                        ("company_id", "=", record.company_id.id),
                    ]).ids,
                })
        elif kind == "transfer":
            candidates = {"receipt": (record.gs25_inventory_receipt_id | record.gs25_shelf_source_receipt_id).ids}
        links = []
        for target, ids in candidates.items():
            if not ids or (dw and target != "dispatch" and not (kind == "case" and target == "case")):
                continue
            try:
                model, scope = self._gs25_workspace_scope(target)
            except AccessError:
                continue
            records = model.search(scope & Domain("id", "in", ids), order="id desc", limit=20)
            for item in records:
                link = {"kind": target, "id": item.id, "title": self._gs25_workspace_name(target, item)}
                if kind == "case":
                    link.update(status=self._gs25_workspace_status(target, item), role={
                        "proposal": _("Đề xuất nguồn"), "dispatch": _("Xuất kho tổng"),
                        "source_dispatch": _("Xuất kho tổng"), "receipt": _("Tiếp nhận nguồn"),
                        "case": _("Hồ sơ cùng chuyến"), "transfer": item.picking_type_id.name if target == "transfer" else False,
                    }[target])
                links.append(link)
        return links

    def _gs25_workspace_cells(self, tab, row):
        if tab == "moves":
            product = row.product_id
            expiration = row.lot_id.expiration_date
            return [
                "\n".join(filter(None, [product.name, product.default_code, product.barcode])),
                row.lot_id.name or "—", format_datetime(self.env, expiration) if expiration else "—",
                "%s %s" % (row.move_id.product_uom_qty, row.move_id.product_uom.name), row.quantity, row.product_uom_id.name,
            ]
        if tab == "count":
            labels = dict(row._fields["result"]._description_selection(self.env))
            return [
                "\n".join(filter(None, [row.actual_product_id.name, row.actual_product_id.default_code,
                                         row.actual_product_id.barcode])), row.source_lot_id.name or "—",
                format_datetime(self.env, row.source_expiration, dt_format="short") if row.source_expiration else "—",
                row.shipped_qty, row.counted_qty if row.is_counted else "—",
                labels.get(row.result) if row.is_counted else _("Chưa đếm"),
            ]
        has_result = row.checked_at or row.accepted_qty or row.rejected_qty
        return [
            "\n".join(filter(None, [row.product_id.name, row.product_id.default_code, row.product_id.barcode])),
            "\n".join(filter(None, [row.lot_id.name or "—", format_datetime(self.env, row.lot_id.expiration_date,
                                                                     dt_format="short") if row.lot_id.expiration_date else None])),
            row.counted_qty,
            row.accepted_qty if has_result else "—", row.failed_qty if has_result else "—",
            row.verification_qty if has_result else "—", row.gs25_gw_quality_progress,
        ]
