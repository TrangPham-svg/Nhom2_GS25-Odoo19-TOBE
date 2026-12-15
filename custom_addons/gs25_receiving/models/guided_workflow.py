from collections import defaultdict

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.tools.misc import formatLang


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
            if self.env.user._gs25_inventory_role() == "dw":
                continue
            proposal.gs25_gw_overview = proposal._gs25_gw_render_overview()

    def _gs25_gw_render_overview(self):
        self.ensure_one()
        pickings = self._gs25_gw_source_pickings()
        central = self.company_id._gs25_get_central_warehouse()
        dispatches = pickings.filtered(lambda doc: central and doc.picking_type_id == central.out_type_id)
        receipts = pickings.filtered("gs25_receipt_scope")
        self.gs25_gw_supply_summary = _(
            "%(handed)s/%(dispatches)s phiếu DW đã bàn giao · %(stored)s/%(receipts)s phiếu nhận đã hoàn tất",
            handed=len(dispatches.filtered("gs25_dispatch_handed_at")), dispatches=len(dispatches),
            stored=len(receipts.filtered(lambda doc: doc.gs25_receiving_state == "completed")),
            receipts=len(receipts),
        ) if pickings else False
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
        done_dispatches = dispatches.filtered(lambda doc: doc.state == "done")
        done_dispatch_ids = set(done_dispatches.ids)
        store_ids = set(stores.ids)
        for move in moves:
            if move.picking_id.id in done_dispatch_ids and move.state == "done":
                value = add(move.product_id, move.product_uom, move.quantity, "shipped")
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
            '<p><strong>{}</strong> · {} · {}</p>{}<p class="text-muted">{}</p><h4>{}</h4>{}'
        ).format(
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

