from collections import defaultdict

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.tools.misc import formatLang, format_datetime


class ReplenishmentProposal(models.Model):
    _inherit = "gs25.replenishment.proposal"

    gs25_gw_overview = fields.Html(
        string="Tổng quan cung ứng", compute="_compute_gs25_gw_overview",
        compute_sudo=False, groups="gs25_receiving.group_receiving_user",
    )
    gs25_gw_supply_summary = fields.Char(
        string="Tiến độ cung ứng", compute="_compute_gs25_gw_overview",
        compute_sudo=False, groups="gs25_receiving.group_receiving_user",
    )

    gs25_gw_has_receipts = fields.Boolean(
        compute="_compute_gs25_gw_overview", compute_sudo=False,
        groups="gs25_receiving.group_receiving_user",
    )

    def _gs25_gw_source_pickings(self):
        self.ensure_one()
        Picking = self.env["stock.picking"]
        return Picking.search([
            ("gs25_proposal_id", "=", self.id),
            ("company_id", "=", self.company_id.id),
        ])

    @api.depends_context("uid", "company")
    def _compute_gs25_gw_overview(self):
        for proposal in self:
            proposal.gs25_gw_overview = False
            proposal.gs25_gw_supply_summary = False
            proposal.gs25_gw_has_receipts = False
            if self.env.user._gs25_inventory_role() == "dw":
                continue
            proposal.gs25_gw_overview = proposal._gs25_gw_render_overview()

    def _gs25_gw_render_overview(self):
        self.ensure_one()
        pickings = self._gs25_gw_source_pickings()
        central = self.company_id._gs25_get_central_warehouse()
        dispatches = pickings.filtered(lambda doc: central and doc.picking_type_id == central.out_type_id)
        receipts = pickings.filtered("gs25_receipt_scope")
        self.gs25_gw_has_receipts = bool(receipts)
        waiting_for_store = receipts and all(
            receipt.gs25_receiving_state == "waiting" and receipt.gs25_dispatch_ready for receipt in receipts
        )
        summary = _(
            "%(handed)s/%(dispatches)s phiếu DW đã bàn giao · %(stored)s/%(receipts)s phiếu nhận đã hoàn tất",
            handed=len(dispatches.filtered(lambda doc: doc.state == "done")), dispatches=len(dispatches),
            stored=len(receipts.filtered(lambda doc: doc.gs25_receiving_state == "completed")),
            receipts=len(receipts),
        )
        if waiting_for_store and all(doc.state in ("done", "cancel") for doc in dispatches):
            summary = _("Đã bàn giao · Chờ NVT tiếp nhận") + " · " + summary
        self.gs25_gw_supply_summary = summary if pickings else False
        stores = self.env["stock.picking"].search([
            ("gs25_inventory_receipt_id", "in", receipts.ids),
            ("gs25_inventory_destination", "=", "store"),
            ("company_id", "=", self.company_id.id),
        ])
        readable_dispatches = set(dispatches.ids)
        moves = self.env["stock.move"].search([
            ("picking_id", "in", (dispatches | stores).ids), ("state", "!=", "cancel"),
        ])
        count_lines = self.env["gs25.receiving.count.line"].search([
            ("picking_id", "in", receipts.filtered(lambda r: r.gs25_count_state == "confirmed").ids),
            ("is_counted", "=", True),
        ]).filtered(lambda line: line.revision == line.picking_id.gs25_count_revision)
        quality_lines = self.env["gs25.receiving.quality.line"].search([
            ("picking_id", "in", receipts.filtered(lambda r: r.gs25_quality_state == "confirmed").ids),
        ]).filtered(lambda line:
            line.revision == line.picking_id.gs25_quality_revision
            and line.count_line_id.revision == line.picking_id.gs25_count_revision
        )
        totals = defaultdict(dict)
        shipped_by_doc = defaultdict(lambda: defaultdict(float))
        values_by_receipt = defaultdict(lambda: defaultdict(dict))

        def add(product, uom, qty, column, per_receipt=False):
            amount = uom._compute_quantity(qty, product.uom_id, round=False)
            bucket = totals[product]
            bucket[column] = bucket.get(column, 0) + amount
            if per_receipt:
                row = values_by_receipt[per_receipt.id][product]
                row[column] = row.get(column, 0) + amount
            return amount

        proposal_lines = self.env["gs25.replenishment.proposal.line"].search([("proposal_id", "=", self.id)])
        for line in proposal_lines:
            add(line.product_id, line.uom_id, line.suggested_qty, "suggested")
            if self.state in ("approved", "ordered"):
                add(line.product_id, line.uom_id, line.approved_qty, "approved")
        done_dispatches = dispatches._gs25_regular_dispatches().filtered(lambda doc: doc.state == "done")
        done_dispatch_ids = set(done_dispatches.ids)
        store_ids = set(stores.ids)
        for move in moves:
            if move.picking_id.id in done_dispatch_ids and move.state == "done":
                value = add(move.product_id, move.product_uom, move.quantity, "shipped")
                shipped_by_doc[move.picking_id.id][move.product_id] += value
            elif move.picking_id in dispatches and move.picking_id.state == "done" and move.state == "done":
                value = move.product_uom._compute_quantity(move.quantity, move.product_id.uom_id, round=False)
                shipped_by_doc[move.picking_id.id][move.product_id] += value
            elif move.picking_id.id in store_ids:
                quantity = move.quantity if move.state == "done" and move.picking_id.state == "done" else 0
                add(move.product_id, move.product_uom, quantity, "stored", move.picking_id.gs25_inventory_receipt_id)
        for line in count_lines:
            add(line.actual_product_id, line.uom_id, line.counted_qty, "received", line.picking_id)
            if line.picking_id.gs25_quality_state == "confirmed" and line.uom_id.is_zero(line.counted_qty):
                add(line.actual_product_id, line.uom_id, 0, "accepted", line.picking_id)
        for line in quality_lines:
            add(line.product_id, line.uom_id, line.accepted_qty, "accepted", line.picking_id)

        precision = self.env["decimal.precision"].precision_get("Product Unit")

        def amount(product, value):
            if value is None:
                return "—"
            return formatLang(self.env, product.uom_id.round(value), digits=precision)

        def table(headers, rows):
            head = Markup("").join(Markup('<th scope="col">{}</th>').format(label) for label in headers)
            body = Markup("").join(Markup("<tr>{}</tr>").format(
                Markup("").join(Markup("<td>{}</td>").format(cell) for cell in row)
            ) for row in rows)
            return Markup('<div class="table-responsive"><table class="table table-sm"><thead><tr>{}</tr></thead><tbody>{}</tbody></table></div>').format(head, body)

        rows = []
        for product, values in sorted(totals.items(), key=lambda item: item[0].display_name):
            pending = None
            # Only present a remaining quantity when all proposal pickings are in scope.
            if self.state == "ordered" and done_dispatch_ids and set(self.picking_ids.ids) == set(pickings.ids) and "approved" in values:
                pending = max(values["approved"] - values.get("shipped", 0), 0)
            rows.append([product.display_name, product.uom_id.name, *(
                amount(product, value) for value in (
                    values.get("suggested"), values.get("approved"), values.get("shipped"),
                    pending, values.get("received"), values.get("accepted"), values.get("stored"),
                )
            )])
        docs = []
        dispatch_labels = dict(dispatches._fields["gs25_dispatch_progress"]._description_selection(self.env))
        receipt_labels = dict(receipts._fields["gs25_receiving_state"]._description_selection(self.env))
        picking_labels = dict(pickings._fields["state"]._description_selection(self.env))
        shown_receipts = {}
        for receipt in receipts:
            shown_receipts[receipt.id] = [
                doc.name for doc in receipt.gs25_dispatch_ids if doc.id in readable_dispatches
            ]
        for dispatch in dispatches:
            status = (
                picking_labels.get(dispatch.state) if dispatch.state == "cancel" else
                dispatch_labels.get(dispatch.gs25_dispatch_progress) or picking_labels.get(dispatch.state)
            )
            for product, value in shipped_by_doc[dispatch.id].items():
                docs.append([dispatch.name, status, product.display_name, product.uom_id.name,
                             amount(product, value), "—", "—", "—"])
            if not shipped_by_doc[dispatch.id]:
                docs.append([dispatch.name, status, "—", "—", "—", "—", "—", "—"])
        for receipt in receipts:
            origins = shown_receipts[receipt.id]
            label = "%s (%s)" % (receipt.name, ", ".join(origins)) if origins else receipt.name
            status = receipt_labels.get(receipt.gs25_receiving_state) or picking_labels.get(receipt.state)
            for product, values in values_by_receipt[receipt.id].items():
                docs.append([label, status, product.display_name, product.uom_id.name, "—", *(
                    amount(product, values.get(column)) for column in ("received", "accepted", "stored")
                )])
            if not values_by_receipt[receipt.id]:
                docs.append([label, status, "—", "—", "—", "—", "—", "—"])
        return Markup(
            '{}<p><strong>{}</strong> · {} · {}</p>{}<p class="text-muted">{}</p><h4>{}</h4>{}'
        ).format(
            self._gs25_gw_render_shipments(dispatches, receipts),
            _("Toàn đề xuất"),
            _("%s chứng từ DW được xem", len(dispatches)),
            _("%s phiếu tiếp nhận được xem", len(receipts)),
            table([_("Sản phẩm"), _("ĐVT"), _("Đề xuất"), _("Phê duyệt"), _("Thực xuất"),
                   _("Chờ giao"), _("Thực nhận"), _("Đạt QC"), _("Đã lưu kho")], rows),
            _("— Chưa có kết quả hoặc chưa đủ dữ liệu trong quyền đọc. Số liệu gồm các kết quả đã chốt."),
            _("Đối chiếu theo chứng từ nguồn"),
            table([_("Chứng từ"), _("Tiến độ"), _("Sản phẩm"), _("ĐVT"), _("Thực xuất"), _("Thực nhận"),
                   _("Đạt QC"), _("Đã lưu kho")], docs),
        )

    def _gs25_gw_render_shipments(self, dispatches, receipts):
        if not (dispatches or receipts):
            return Markup('<p class="text-muted">{}</p>').format(
                _("Chưa có chuyến hàng trong phạm vi bạn được xem.")
            )

        receipt_action = self.env.ref("gs25_receiving.action_receiving_picking")
        exceptions = self.env["gs25.receiving.exception"].search([("picking_id", "in", receipts.ids)])
        exceptions_by_receipt = exceptions.grouped("picking_id")
        stores_by_receipt = self.env["stock.picking"].search([
            ("gs25_inventory_receipt_id", "in", receipts.ids),
            ("gs25_inventory_destination", "=", "store"),
        ]).grouped("gs25_inventory_receipt_id")
        stage_labels = dict(receipts._fields["gs25_receiving_state"]._description_selection(self.env))
        dispatch_labels = dict(dispatches._fields["gs25_dispatch_progress"]._description_selection(self.env))
        picking_labels = dict(dispatches._fields["state"]._description_selection(self.env))
        receipts_by_dispatch = defaultdict(lambda: self.env["stock.picking"])
        for receipt in receipts:
            for source_id in set(receipt.gs25_dispatch_ids.ids).intersection(dispatches.ids):
                receipts_by_dispatch[source_id] |= receipt

        def schedule(doc):
            return format_datetime(self.env, doc.scheduled_date, dt_format="short") if doc.scheduled_date else "—"

        def receipt_row(receipt):
            stage = stage_labels.get(receipt.gs25_receiving_state) or picking_labels.get(receipt.state)
            if receipt.gs25_receiving_state == "waiting" and receipt.gs25_dispatch_ready:
                stage = _("Đã bàn giao · Chờ NVT tiếp nhận")
            guidance = receipt.gs25_gw_next_step
            related = Markup("").join(
                Markup('<a class="me-2" href="/odoo/stock.picking/{}">{}</a>').format(store.id, store.name)
                for store in stores_by_receipt.get(receipt, ())
            ) + Markup("").join(
                Markup('<a class="me-2" href="/odoo/gs25.receiving.exception/{}">{}</a>').format(case.id, case.name)
                for case in exceptions_by_receipt.get(receipt, ())
            )
            can_operate = self.env.user.has_group("gs25_receiving.group_receiving_user")
            primary = can_operate and bool(guidance) and receipt.gs25_receiving_state not in ("completed", False)
            return Markup(
                '<div class="mt-2 border-top pt-2">'
                '<strong>{}</strong> <span class="badge text-bg-light">{}</span>'
                '<div class="small text-muted">{} {}</div>{}{}'
                '<a class="btn btn-sm {} mt-2" href="/odoo/action-{}/{}">{}</a></div>'
            ).format(
                receipt.name, stage, _("Dự kiến nhận"), schedule(receipt),
                Markup('<div class="small mt-1">{}</div>').format(guidance) if guidance else "",
                Markup('<div class="small mt-1">{}</div>').format(related) if related else "",
                "btn-primary" if primary else "btn-outline-secondary", receipt_action.id, receipt.id,
                _("Mở phiếu tiếp nhận"),
            )

        cards = []
        shown_receipts = self.env["stock.picking"]
        for dispatch in dispatches.sorted(lambda doc: (doc.scheduled_date or fields.Datetime.now(), doc.id)):
            linked = receipts_by_dispatch[dispatch.id]
            shown_receipts |= linked
            completed = dispatch.state == "done"
            status = picking_labels.get(dispatch.state)
            if dispatch.state not in ("done", "cancel"):
                status = dispatch_labels.get(dispatch.gs25_dispatch_progress) or status
            kind = _("Chuyến theo phương án ngoại lệ") if dispatch.gs25_resolution_plan_id else _("Chuyến cung ứng")
            waiting = ""
            if not linked and dispatch.state != "cancel":
                waiting = _("Chưa có phiếu tiếp nhận trong phạm vi bạn được xem.") if completed else _(
                    "Chờ kho tổng chuẩn bị và bàn giao."
                )
            cards.append(Markup(
                '<section class="border rounded p-2 mb-2">'
                '<div class="small text-muted">{}</div><strong><a href="/odoo/stock.picking/{}">{}</a></strong> '
                '<span class="badge text-bg-light">{}</span>'
                '<div class="small text-muted">{} {}</div>'
                '<div class="small">{}</div>{}</section>'
            ).format(kind, dispatch.id, dispatch.name, status, _("Dự kiến xuất"), schedule(dispatch),
                     waiting, Markup("").join(receipt_row(receipt) for receipt in linked)))

        for receipt in receipts - shown_receipts:
            cards.append(Markup('<section class="border rounded p-2 mb-2">{}</section>').format(receipt_row(receipt)))
        return Markup('<div class="mb-3">{}</div>').format(Markup("").join(cards))

    def action_gs25_gw_open_receipts(self):
        self.ensure_one()
        self.check_access("read")
        if not self.env.user.has_group("gs25_receiving.group_receiving_user") or self.env.user._gs25_inventory_role() == "dw":
            raise AccessError(_("Bạn không có quyền mở danh sách tiếp nhận từ đề xuất này."))
        receipts = self._gs25_gw_source_pickings().filtered("gs25_receipt_scope")
        action = self.env["ir.actions.actions"]._for_xml_id("gs25_receiving.action_receiving_picking")
        action.update(domain=[("id", "in", receipts.ids)], context={})
        if len(receipts) == 1:
            action.update(res_id=receipts.id, views=[(self.env.ref("gs25_receiving.view_receiving_picking_form").id, "form")])
        return action


class StockPicking(models.Model):
    _inherit = "stock.picking"

    gs25_gw_intake_step = fields.Char(string="Ghi nhận NVT/IN", compute="_compute_gs25_gw_steps", compute_sudo=False)
    gs25_gw_storage_step = fields.Char(string="Lưu kho NVT/STOR", compute="_compute_gs25_gw_steps", compute_sudo=False)
    gs25_gw_next_step = fields.Char(string="Việc tiếp theo", compute="_compute_gs25_gw_steps", compute_sudo=False)

    gs25_gw_receiving_panel = fields.Html(
        compute="_compute_gs25_gw_receiving_panel", compute_sudo=False,
        groups="gs25_receiving.group_receiving_user",
    )
    gs25_gw_count_complete = fields.Boolean(compute="_compute_gs25_gw_receiving_panel", compute_sudo=False)
    gs25_gw_quality_complete = fields.Boolean(compute="_compute_gs25_gw_receiving_panel", compute_sudo=False)
    gs25_gw_can_prepare_quality = fields.Boolean(compute="_compute_gs25_gw_receiving_panel", compute_sudo=False)

    @api.depends_context("uid", "company")
    def _compute_gs25_gw_receiving_panel(self):
        count_model = self.env["gs25.receiving.count.line"]
        quality_model = self.env["gs25.receiving.quality.line"]
        for receipt in self:
            receipt.gs25_gw_receiving_panel = False
            receipt.gs25_gw_count_complete = False
            receipt.gs25_gw_quality_complete = False
            receipt.gs25_gw_can_prepare_quality = False
            if (not receipt.gs25_receipt_scope or not receipt.gs25_receiving_state
                    or self.env.user._gs25_inventory_role() == "dw"
                    or not self.env.user.has_group("gs25_receiving.group_receiving_user")):
                continue
            counts = count_model.search([
                ("picking_id", "=", receipt.id), ("revision", "=", receipt.gs25_count_revision),
            ])
            checks = quality_model.search([
                ("picking_id", "=", receipt.id), ("revision", "=", receipt.gs25_quality_revision),
                ("count_line_id", "in", counts.ids),
            ])
            counted = counts.filtered("is_counted")
            receipt.gs25_gw_count_complete = bool(counts) and counted == counts
            receipt.gs25_gw_can_prepare_quality = bool(
                counted.filtered(lambda line: line.counted_qty > 0) - checks.count_line_id
            )
            checked = defaultdict(float)
            for line in checks:
                checked[line.count_line_id.id] += line.accepted_qty + line.rejected_qty
            receipt.gs25_gw_quality_complete = receipt.gs25_gw_count_complete and all(
                line.uom_id.compare(checked[line.id], line.counted_qty) == 0 for line in counts
            )
            if receipt.gs25_receiving_state == "quality" and receipt.gs25_gw_quality_complete:
                now = fields.Datetime.now()
                receipt.gs25_gw_quality_complete = all(check._gs25_quality_ready_to_confirm(now) for check in checks)
            receipt.gs25_gw_receiving_panel = receipt._gs25_gw_render_receiving_panel(counts, counted, checks)

    def _gs25_gw_render_receiving_panel(self, counts, counted, checks):
        stage = self.gs25_receiving_state
        steps = [_("Bàn giao"), _("Tiếp nhận"), _("Kiểm đếm"), _("QC"), _("Ghi nhận NVT/IN"), _("Lưu kho NVT/STOR")]
        index = {"waiting": 1 if self.gs25_dispatch_ready else 0, "counting": 2, "quality": 3,
                 "ready": 4, "stock_pending": 5, "completed": 6}[stage]
        if stage == "completed":
            stores = self.env["stock.picking"].search([
                ("gs25_inventory_receipt_id", "=", self.id),
                ("gs25_inventory_destination", "=", "store"), ("state", "=", "done"),
            ], limit=1)
            if not stores:
                steps[-1] = _("Đối chiếu NVT/STOR")
                index = 5
        step_html = []
        for pos, label in enumerate(steps):
            color = "success" if pos < index else "primary" if pos == index else "light"
            aria = Markup(' aria-current="step"') if pos == index else ""
            step_html.append(Markup('<li class="badge text-bg-{} py-2 me-1 mb-1"{}>{}</li>').format(color, aria, label))

        def quantity(lines, field_name):
            amounts = defaultdict(float)
            for line in lines:
                amounts[line.uom_id] += line[field_name]
            return " · ".join(
                "%s %s" % (formatLang(self.env, unit.round(qty), dp="Product Unit"), unit.name)
                for unit, qty in sorted(amounts.items(), key=lambda item: item[0].id)
            ) or "—"

        discrepancies = counted.filtered(lambda line: line.result not in ("matched", "pending"))
        messages = []
        if discrepancies:
            messages.append(_("Có %s dòng sai lệch kiểm đếm. Mở bảng kiểm đếm để đối chiếu.", len(discrepancies)))
        if any(check.failed_qty or check.verification_qty for check in checks):
            messages.append(_("Có hàng không đạt hoặc chờ xác minh. Đối chiếu từng dòng QC trước khi ghi tồn."))
        if stage == "counting" and not self.gs25_gw_count_complete:
            messages.append(_("Còn %s dòng chưa đếm. Đánh dấu cả dòng thực nhận bằng 0.", len(counts - counted)))
        if stage == "quality" and not self.gs25_gw_quality_complete:
            messages.append(_("Hoàn thành số lượng QC cho từng dòng trước khi xác nhận chất lượng."))
        if stage == "waiting" and self.gs25_dispatch_ready:
            messages.append(_("Đã bàn giao · Chờ NVT tiếp nhận. Bắt đầu tiếp nhận khi hàng đến."))
        measured_checks = checks.filtered(
            lambda line: line.checked_at or line.accepted_qty or line.rejected_qty or line.explicit_split
        )
        qty_rows = [
            (_("DW bàn giao"), quantity(counts, "shipped_qty")),
            (_("Thực đếm"), quantity(counted, "counted_qty")),
            (_("Dòng có sai lệch"), str(len(discrepancies)) if counted else "—"),
            (_("Đạt QC"), quantity(measured_checks, "accepted_qty")),
            (_("Không đạt"), quantity(measured_checks, "failed_qty")),
            (_("Chờ xác minh"), quantity(measured_checks, "verification_qty")),
        ]
        cards = Markup("").join(Markup(
            '<div class="col"><div class="border rounded p-2 h-100">'
            '<div class="small text-muted">{}</div><strong>{}</strong></div></div>'
        ).format(label, value) for label, value in qty_rows)
        return Markup(
            '<ol class="list-unstyled d-flex flex-wrap mb-2" aria-label="{}">{}</ol>{}'
            '<div class="row row-cols-2 row-cols-lg-3 g-2 mb-3">{}</div>'
        ).format(
            _("Tiến độ tiếp nhận"), Markup("").join(step_html),
            Markup('<div class="alert alert-warning py-2 mb-2" role="status">{}</div>').format(
                Markup("<br/>").join(messages)
            ) if messages else "", cards,
        )

    @api.depends("gs25_receiving_state", "gs25_dispatch_ready", "state", "gs25_inventory_transfer_ids.state")
    def _compute_gs25_gw_steps(self):
        for receipt in self:
            receipt.gs25_gw_intake_step = False
            receipt.gs25_gw_storage_step = False
            receipt.gs25_gw_next_step = False
            if not receipt.gs25_receipt_scope or self.env.user._gs25_inventory_role() == "dw":
                continue
            stage = receipt.gs25_receiving_state
            receipt.gs25_gw_intake_step = (
                _("Đã ghi nhận nhập kho") if stage in ("stock_pending", "completed") else
                _("Kiểm tra điều kiện ghi nhận") if stage == "ready" else _("Chưa đến bước")
            )
            if stage == "stock_pending":
                receipt.gs25_gw_storage_step = _("Chờ lưu kho hàng đạt")
            elif stage == "completed":
                stores = self.env["stock.picking"].search([
                    ("gs25_inventory_receipt_id", "=", receipt.id),
                    ("gs25_inventory_destination", "=", "store"), ("state", "=", "done"),
                ], limit=1)
                receipt.gs25_gw_storage_step = _("Đã lưu kho") if stores else _("Kiểm tra chứng từ liên quan")
            else:
                receipt.gs25_gw_storage_step = _("Chưa đến bước")
            receipt.gs25_gw_next_step = {
                "waiting": _("Nhân viên NVT tiếp nhận khi hàng đến.") if receipt.gs25_dispatch_ready
                           else _("Chờ kho tổng hoàn tất bàn giao."),
                "counting": _("Nhân viên NVT mở dòng kiểm đếm và xác nhận toàn phiếu."),
                "quality": _("Nhân viên NVT kiểm tra thực nhận theo sản phẩm và lô."),
                "ready": _("Nhân viên NVT xem điều kiện ghi nhận nhập hoặc cách ly."),
                "stock_pending": _("Nhân viên NVT mở chứng từ lưu kho hàng đạt."),
                "completed": _("Theo dõi ngoại lệ còn mở. Chỉ bổ sung lên kệ khi có nhu cầu."),
            }.get(stage, False)

    def action_gs25_gw_open_storage(self):
        self.ensure_one()
        self._gs25_check_receiving(allow_posted=True)
        stores = self.env["stock.picking"].search([
            ("gs25_inventory_receipt_id", "=", self.id),
            ("gs25_inventory_destination", "=", "store"), ("state", "not in", ("done", "cancel")),
            ("company_id", "=", self.company_id.id),
        ])
        action = {
            "type": "ir.actions.act_window", "name": _("Lưu kho hàng đạt"),
            "res_model": "stock.picking", "domain": [("id", "in", stores.ids)],
            "views": [(False, "list"), (self.env.ref("gs25_receiving.view_receiving_picking_form").id, "form")],
        }
        if len(stores) == 1:
            action.update(res_id=stores.id, views=action["views"][1:])
        return action

