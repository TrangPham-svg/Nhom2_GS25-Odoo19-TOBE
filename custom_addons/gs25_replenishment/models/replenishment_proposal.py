from math import isfinite

from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.orm.domains import Domain
from odoo.tools import SQL, formatLang
from odoo.tools.float_utils import float_compare


# A07. PHIẾU TỔNG HỢP ĐỀ XUẤT ĐẶT HÀNG BỔ SUNG
class GS25ReplenishmentProposal(models.Model):
    _name = "gs25.replenishment.proposal"
    _inherit = ["mail.thread", "gs25.replenishment.mixin"]
    _mail_post_access = "write"
    _description = "Phiếu đề xuất đặt hàng bổ sung GS25"
    _order = "proposal_date desc, id desc"

    _unique_name = models.Constraint(
        "UNIQUE(name)",
        "Mã phiếu đề xuất không được trùng.",
    )

    # 1. THÔNG TIN PHIẾU ĐỀ XUẤT
    _gs25_unnumbered_label = "Phiếu chưa cấp mã"

    name = fields.Char(
        string="Mã phiếu",
        readonly=True,
        copy=False,
    )

    @api.depends("name")
    def _compute_display_name(self):
        for proposal in self:
            proposal.display_name = proposal.name or self._gs25_unnumbered_label
            if not proposal.name and proposal._origin.id:
                proposal.display_name += f" #{proposal._origin.id}"

    @api.model
    def _search_display_name(self, operator, value):
        if operator in Domain.NEGATIVE_OPERATORS:
            return ~self._search_display_name(Domain.NEGATIVE_OPERATORS[operator], value)

        if operator in ("like", "ilike", "=like", "=ilike"):
            comparison = SQL("ILIKE") if operator.endswith("ilike") else SQL("LIKE")
            value = value or ""
            if not operator.startswith("="):
                value = f"%{value}%"
        elif operator == "=":
            comparison = SQL("=")
            value = value or ""
        elif operator == "in":
            comparison = SQL("= ANY")
            value = [item or "" for item in value]
        else:
            return super()._search_display_name(operator, value)

        def to_sql(model, alias, query):
            label = SQL(
                "COALESCE(%s, %s || CAST(%s AS text))",
                model._field_to_sql(alias, "name", query),
                self._gs25_unnumbered_label + " #",
                model._field_to_sql(alias, "id", query),
            )
            return SQL("%s %s (%s)", label, comparison, value)

        return Domain.custom(to_sql=to_sql)

    proposal_date = fields.Datetime(
        string="Thời điểm kiểm tra tồn",
        default=fields.Datetime.now,
        required=True,
        readonly=True,
    )

    company_id = fields.Many2one(
        "res.company",
        string="Công ty",
        default=lambda self: self.env.company,
        required=True,
        readonly=True,
    )

    warehouse_id = fields.Many2one(
        "stock.warehouse",
        string="Kho cửa hàng",
        required=True,
        readonly=True,
    )

    location_id = fields.Many2one(
        "stock.location",
        string="Vị trí tồn kho",
        related="warehouse_id.lot_stock_id",
        store=True,
    )

    requested_by_id = fields.Many2one(
        "res.users",
        string="Người lập đề xuất",
        default=lambda self: self.env.user,
        required=True,
        readonly=True,
    )

    source = fields.Selection(
        [
            ("manual", "Nhân viên kiểm tra"),
            ("cron", "Hệ thống tự động"),
        ],
        string="Nguồn đề xuất",
        default="manual",
        required=True,
        readonly=True,
    )

    state = fields.Selection(
        [
            ("draft", "Nháp"),
            ("waiting", "Chờ quản lý duyệt"),
            ("approved", "Đã duyệt"),
            ("ordered", "Đã tạo đơn đặt hàng"),
            ("rejected", "Bị từ chối"),
            ("cancelled", "Đã hủy"),
        ],
        string="Trạng thái",
        default="draft",
        required=True,
        readonly=True,
        copy=False,
        tracking=True,
    )

    line_ids = fields.One2many(
        "gs25.replenishment.proposal.line",
        "proposal_id",
        string="Sản phẩm đề xuất",
        copy=False,
    )

    note = fields.Text(
        string="Ghi chú của nhân viên",
        copy=False,
    )

    # 2. THAM SỐ TÍNH ĐỀ XUẤT (LƯU LẠI ĐỂ TRUY VẾT)
    sales_history_days = fields.Integer(
        string="Số ngày lấy dữ liệu bán",
        readonly=True,
    )

    lead_days = fields.Integer(
        string="Thời gian giao hàng (ngày)",
        readonly=True,
    )

    coverage_days = fields.Integer(
        string="Số ngày bán cần dự trữ",
        readonly=True,
    )

    # 3. THÔNG TIN DUYỆT CỦA QUẢN LÝ
    submitted_date = fields.Datetime(
        string="Thời điểm gửi duyệt lần đầu",
        readonly=True,
        copy=False,
    )

    resubmitted_date = fields.Datetime(
        string="Thời điểm gửi lại gần nhất",
        readonly=True,
        copy=False,
    )

    returned_by_id = fields.Many2one(
        "res.users", string="Người trả bổ sung gần nhất", readonly=True, copy=False,
    )

    returned_date = fields.Datetime(
        string="Thời điểm trả bổ sung gần nhất", readonly=True, copy=False,
    )

    return_reason = fields.Text(
        string="Lý do trả bổ sung gần nhất", readonly=True, copy=False,
    )

    approved_by_id = fields.Many2one(
        "res.users",
        string="Quản lý duyệt",
        readonly=True,
        copy=False,
    )

    approved_date = fields.Datetime(
        string="Thời điểm duyệt",
        readonly=True,
        copy=False,
    )

    rejected_by_id = fields.Many2one(
        "res.users",
        string="Quản lý từ chối",
        readonly=True,
        copy=False,
    )

    rejected_date = fields.Datetime(
        string="Thời điểm từ chối",
        readonly=True,
        copy=False,
    )

    reject_reason = fields.Text(
        string="Lý do từ chối",
        readonly=True,
        copy=False,
    )

    cancelled_by_id = fields.Many2one(
        "res.users", string="Người hủy", readonly=True, copy=False,
    )

    cancelled_date = fields.Datetime(
        string="Thời điểm hủy", readonly=True, copy=False,
    )

    cancel_reason = fields.Text(
        string="Lý do hủy", readonly=True, copy=False,
    )

    manager_note = fields.Text(
        string="Ghi chú của quản lý",
        copy=False,
    )

    # 4. ĐƠN ĐẶT HÀNG ĐIỆN TỬ
    picking_ids = fields.One2many(
        "stock.picking", "gs25_proposal_id", string="Chứng từ cung ứng",
        readonly=True,
    )

    move_ids = fields.One2many(
        "stock.move", "gs25_proposal_id", string="Dịch chuyển cung ứng",
        readonly=True,
    )

    # 5. TỔNG HỢP
    line_count = fields.Integer(
        string="Số sản phẩm",
        compute="_compute_totals",
    )

    total_suggested_qty = fields.Float(
        string="Tổng SL đề xuất chưa tách đơn vị",
        compute="_compute_totals",
        digits="Product Unit",
    )

    total_approved_qty = fields.Float(
        string="Tổng SL xem xét chưa tách đơn vị",
        compute="_compute_totals",
        digits="Product Unit",
    )

    suggested_qty_summary = fields.Char(
        string="Tổng SL đề xuất", compute="_compute_qty_summaries",
    )
    planned_qty_summary = fields.Char(
        string="Tổng SL dự kiến duyệt", compute="_compute_qty_summaries",
    )
    approved_qty_summary = fields.Char(
        string="Tổng SL đã duyệt", compute="_compute_qty_summaries",
    )
    show_approved_qty = fields.Boolean(compute="_compute_show_approved_qty")

    adjusted_line_count = fields.Integer(
        string="Số dòng quản lý điều chỉnh",
        compute="_compute_totals",
    )

    @api.depends(
        "line_ids.suggested_qty",
        "line_ids.approved_qty",
        "line_ids.is_adjusted",
    )
    def _compute_totals(self):
        for proposal in self:
            lines = proposal.line_ids
            proposal.line_count = len(lines)
            proposal.total_suggested_qty = sum(lines.mapped("suggested_qty"))
            proposal.total_approved_qty = sum(lines.mapped("approved_qty"))
            proposal.adjusted_line_count = len(lines.filtered("is_adjusted"))

    @api.depends("state", "approved_date")
    def _compute_show_approved_qty(self):
        for proposal in self:
            proposal.show_approved_qty = (
                proposal.state in ("approved", "ordered")
                or (proposal.state == "cancelled" and bool(proposal.approved_date))
            )

    @api.depends(
        "state", "show_approved_qty", "line_ids.uom_id.name",
        "line_ids.suggested_qty", "line_ids.approved_qty",
    )
    @api.depends_context("lang")
    def _compute_qty_summaries(self):
        for proposal in self:
            by_uom = proposal.line_ids.grouped("uom_id")
            proposal.suggested_qty_summary = proposal._gs25_format_qty_summary(by_uom, "suggested_qty")
            proposal.planned_qty_summary = False
            proposal.approved_qty_summary = False
            if proposal.state == "waiting":
                proposal.planned_qty_summary = proposal._gs25_format_qty_summary(by_uom, "approved_qty")
            elif proposal.show_approved_qty:
                proposal.approved_qty_summary = proposal._gs25_format_qty_summary(by_uom, "approved_qty")

    def _gs25_format_qty_summary(self, by_uom, field_name):
        if not by_uom:
            return False
        if not all(by_uom):
            return "%s dòng sản phẩm" % sum(len(lines) for lines in by_uom.values())
        return " · ".join(
            "%s %s" % (formatLang(self.env, sum(lines.mapped(field_name)), dp="Product Unit"), uom.name)
            for uom, lines in by_uom.items()
        )

    # 6. QUYỀN THAO TÁC TRÊN GIAO DIỆN
    can_edit_draft = fields.Boolean(compute="_compute_permissions")
    can_remove_lines = fields.Boolean(compute="_compute_can_remove_lines")
    can_review = fields.Boolean(compute="_compute_permissions")
    can_cancel = fields.Boolean(compute="_compute_permissions")
    can_order = fields.Boolean(compute="_compute_permissions")
    can_delete_draft = fields.Boolean(compute="_compute_can_delete_draft")

    @api.depends("can_edit_draft", "line_ids")
    @api.depends_context("uid", "company")
    def _compute_can_remove_lines(self):
        for proposal in self:
            proposal.can_remove_lines = (
                proposal.can_edit_draft and bool(proposal.line_ids)
                and proposal.line_ids.has_access("unlink")
            )

    @api.depends(
        "state", "requested_by_id", "submitted_date", "returned_date", "approved_date", "rejected_date",
        "picking_ids", "move_ids", "line_ids.supply_move_ids",
    )
    @api.depends_context("uid")
    def _compute_can_delete_draft(self):
        for proposal in self:
            proposal.can_delete_draft = (
                bool(proposal.id) and proposal.has_access("unlink")
                and proposal._gs25_can_delete_draft()
            )

    def _gs25_can_delete_draft(self):
        self.ensure_one()
        if (
            self.state != "draft"
            or not (self.requested_by_id.id == self.env.uid or self._gs25_is_manager())
            or self.submitted_date or self.returned_date or self.approved_date or self.rejected_date
        ):
            return False

        return not self._gs25_has_supply_documents()

    def _gs25_has_supply_documents(self):
        self.ensure_one()
        # Kiểm tra cả liên kết kho mà quyền đọc của người dùng có thể ẩn.
        proposal = self.sudo()
        return bool(proposal.picking_ids or proposal.move_ids or proposal.line_ids.supply_move_ids)

    def _gs25_can_cancel(self, is_manager):
        self.ensure_one()
        if not (is_manager or self.requested_by_id.id == self.env.uid):
            return False

        cancellable = (
            self.state == "waiting"
            or (self.state == "draft" and self.returned_date)
            or (self.state == "approved" and is_manager)
        )
        return bool(cancellable and not self._gs25_has_supply_documents())

    @api.depends(
        "state", "requested_by_id", "returned_date",
        "picking_ids", "move_ids", "line_ids.supply_move_ids",
    )
    @api.depends_context("uid")
    def _compute_permissions(self):
        is_manager = self._gs25_is_manager()

        for proposal in self:
            is_owner = proposal.requested_by_id.id == self.env.uid
            can_write = proposal.has_access("write")
            proposal.can_edit_draft = can_write and proposal.state == "draft" and (
                is_owner or is_manager
            )
            proposal.can_review = can_write and proposal.state == "waiting" and is_manager
            proposal.can_cancel = can_write and proposal._gs25_can_cancel(is_manager)
            proposal.can_order = (
                can_write and is_manager and proposal.state == "approved" and not proposal.picking_ids
            )

    def _gs25_protected_fields(self):
        return {
            "name", "state", "proposal_date", "company_id", "warehouse_id",
            "requested_by_id", "source", "sales_history_days", "lead_days",
            "coverage_days", "submitted_date", "approved_by_id",
            "approved_date", "rejected_by_id", "rejected_date",
            "reject_reason", "picking_ids", "move_ids", "resubmitted_date",
            "returned_by_id", "returned_date", "return_reason",
            "cancelled_by_id", "cancelled_date", "cancel_reason",
        }

    # 7. KIỂM SOÁT TẠO VÀ CHỈNH SỬA PHIẾU
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su or not self.env.context.get("gs25_proposal_internal"):
            raise AccessError(
                "Phiếu đề xuất được tạo tự động từ chức năng "
                "Kiểm tra tồn kho & tạo đề xuất."
            )

        return super().create([
            dict(vals, state="draft", name=False, submitted_date=False)
            for vals in vals_list
        ])

    def write(self, vals):
        self._gs25_lock_records()

        if self._gs25_protected_fields().intersection(vals):
            raise AccessError(
                "Không được chỉnh sửa trực tiếp thông tin xử lý của phiếu đề xuất. "
                "Vui lòng sử dụng các nút nghiệp vụ trên phiếu."
            )

        is_manager = self._gs25_is_manager()

        for proposal in self:
            if proposal.state == "draft":
                if not (
                    proposal.requested_by_id.id == self.env.uid or is_manager
                ):
                    raise AccessError(
                        "Chỉ người lập hoặc quản lý mới được chỉnh sửa phiếu Nháp."
                    )

                if not set(vals).issubset({"note", "line_ids"}):
                    raise AccessError("Phiếu Nháp chỉ được cập nhật ghi chú.")

            elif proposal.state == "waiting":
                if not (is_manager and set(vals).issubset({
                    "manager_note", "line_ids",
                })):
                    raise AccessError(
                        "Phiếu đã gửi quản lý. Chỉ quản lý được điều chỉnh "
                        "số lượng và ghi chú duyệt."
                    )

            else:
                raise AccessError(
                    "Phiếu đề xuất đã được duyệt, từ chối hoặc hủy, "
                    "không được chỉnh sửa."
                )

        return super().write(vals)

    def _gs25_write_internal(self, vals):
        return super(GS25ReplenishmentProposal, self).write(vals)

    def action_delete_draft(self):
        self.ensure_one()
        self.unlink()
        return self.env["ir.actions.actions"]._for_xml_id(
            "gs25_replenishment.action_gs25_replenishment_proposals"
        )

    def unlink(self):
        self._gs25_lock_records("unlink")

        for proposal in self:
            if not proposal._gs25_can_delete_draft():
                raise AccessError(
                    "Chỉ người lập hoặc quản lý được xóa phiếu Nháp "
                    "chưa từng gửi duyệt và chưa có chứng từ cung ứng."
                )

        self.line_ids.sudo().with_context(gs25_proposal_line_internal=True).unlink()
        return super().unlink()

    # 8. A05. KIỂM TRA TỒN KHO VÀ PHÁT HIỆN SẢN PHẨM CẦN BỔ SUNG
    @api.model
    def _gs25_get_pending_product_ids(self, company):
        """
        Sản phẩm đang nằm trong đề xuất chưa kết thúc
        hoặc đơn đặt hàng chưa xác nhận, không đề xuất lặp lại.
        Đơn đã xác nhận được tính vào số lượng sắp nhập.
        """
        skip_id = self.env.context.get("gs25_skip_pending_proposal")
        proposals = self.sudo().search([
            ("company_id", "=", company.id),
            ("state", "in", ["draft", "waiting", "approved", "ordered"]),
            ("id", "!=", skip_id or 0),
        ])
        proposals = proposals.filtered(
            lambda proposal: proposal.state != "ordered"
            or not proposal.picking_ids
        )
        return set(proposals.line_ids.product_id.ids)

    @api.model
    def _gs25_get_replenishment_candidates(self, company):
        warehouse, central = company._gs25_check_supply_config()
        store_location = warehouse.lot_stock_id

        orderpoints = self.env["stock.warehouse.orderpoint"].search([
            ("gs25_is_replenishment", "=", True),
            ("active", "=", True),
            ("company_id", "=", company.id),
            ("location_id", "=", store_location.id),
            ("trigger", "=", "manual"),
            ("product_id.active", "=", True),
        ], order="product_id")

        if not orderpoints:
            return []

        pending_product_ids = self._gs25_get_pending_product_ids(company)
        orderpoints = orderpoints.filtered(
            lambda op: op.product_id.id not in pending_product_ids
        )

        history_days = company.gs25_sales_history_days
        average_sales = self.env["gs25.pos.sale.import"]._gs25_get_average_daily_sales(
            orderpoints.product_id,
            history_days,
            company,
        )

        products = orderpoints.product_id
        forecasts = warehouse._gs25_qualified_forecast(products)
        source = central._gs25_qualified_stock(products, supply=True)
        allocations = central._gs25_qualified_allocations(products, source)
        availability = {product.id: sum(qty for _quant, qty in allocations[product.id]) for product in products}
        decisions = self._gs25_replenishment_decisions(orderpoints, company, warehouse, forecasts, availability)
        candidates = []

        for orderpoint in orderpoints:
            product = orderpoint.product_id
            rounding = product.uom_id.rounding
            snapshot = forecasts[product.id]
            calc = decisions[orderpoint.id]
            avg_daily_sales = calc["ads"] if calc["method"] == "adaptive" else average_sales.get(product.id, 0.0)
            suggested_qty = calc["quantity"]
            source_available_qty = availability[product.id]
            if (float_compare(suggested_qty, 0, precision_rounding=rounding) <= 0
                    and not (calc["method"] == "adaptive" and (
                        float_compare(calc["raw"], 0, precision_rounding=rounding) > 0 or calc["warnings"]
                    ))):
                continue

            candidates.append({
                "product_id": product.id,
                "orderpoint_id": orderpoint.id,
                "on_hand_qty": snapshot["physical"],
                "eligible_on_hand_qty": snapshot["eligible"],
                "eligible_available_qty": snapshot["available"],
                "ineligible_on_hand_qty": snapshot["physical"] - snapshot["eligible"],
                "qualified_snapshot": True,
                "source_available_qty": source_available_qty,
                "source_shortage_qty": max(0.0, product.uom_id.round(calc["raw"] - source_available_qty)),
                "incoming_qty": calc["incoming"],
                "outgoing_qty": calc["outgoing"],
                "forecast_qty": calc["forecast"],
                "replenishment_basis": calc,
                "min_qty": orderpoint.product_min_qty,
                "max_qty": orderpoint.product_max_qty,
                "pack_qty": orderpoint.gs25_pack_qty,
                "avg_daily_sales": avg_daily_sales,
                "suggested_qty": suggested_qty,
                "approved_qty": suggested_qty,
            })

        return candidates

    @api.model
    def _gs25_generate_proposal(self, company=None, source="manual"):
        """A05-A07. Kiểm tra tồn kho và lập phiếu tổng hợp đề xuất."""
        company = company or self.env.company
        warehouse = company._gs25_check_replenishment_config()

        # Khóa theo công ty để hai lần kiểm tra cùng lúc không tạo phiếu trùng
        self.env.cr.execute(
            "SELECT pg_advisory_xact_lock(%s, %s)",
            (250001, company.id),
        )

        candidates = self._gs25_get_replenishment_candidates(company)

        if not candidates:
            return self.browse()

        proposal = self.sudo().with_context(gs25_proposal_internal=True).create({
            "requested_by_id": self.env.uid,
            "company_id": company.id,
            "warehouse_id": warehouse.id,
            "source": source,
            "sales_history_days": company.gs25_sales_history_days,
            "lead_days": company.gs25_lead_days,
            "coverage_days": company.gs25_coverage_days,
            "line_ids": [Command.create(vals) for vals in candidates],
        })

        proposal = proposal.with_env(self.env)
        proposal.message_post(body=Markup(
            "<p><strong>Đã kiểm tra tồn kho tại %s</strong></p>"
            "<p>Số sản phẩm cần bổ sung: %s<br/>Tổng số lượng đề xuất: %s</p>"
        ) % (
            warehouse.lot_stock_id.complete_name,
            proposal.line_count,
            proposal.suggested_qty_summary,
        ))
        return proposal

    @api.model
    def action_gs25_generate_proposal(self):
        if not self.env.user.has_group(self._gs25_user_group):
            raise AccessError(
                "Bạn không có quyền kiểm tra tồn kho và lập đề xuất đặt hàng."
            )

        proposal = self._gs25_generate_proposal()

        if not proposal:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": "Không có sản phẩm cần bổ sung",
                    "message": "Tồn kho dự báo của các sản phẩm đều cao hơn "
                               "mức tối thiểu, hoặc sản phẩm đang có đề xuất "
                               "chưa xử lý.",
                    "type": "info",
                    "sticky": False,
                },
            }

        return {
            "type": "ir.actions.act_window",
            "name": "Phiếu đề xuất đặt hàng",
            "res_model": self._name,
            "res_id": proposal.id,
            "view_mode": "form",
            "target": "current",
        }

    @api.model
    def _gs25_cron_generate_proposals(self):
        companies = self.env["res.company"].search([
            ("gs25_auto_check", "=", True),
        ])

        for company in companies:
            if not company._gs25_get_store_warehouse():
                continue

            proposal = self.with_company(company)._gs25_generate_proposal(
                company,
                source="cron",
            )

            if proposal:
                users = proposal._gs25_get_group_users(
                    self._gs25_manager_group,
                    exclude_current=False,
                )
                proposal._gs25_notify_users(
                    users,
                    "GS25 - Có sản phẩm cần đặt hàng bổ sung",
                    Markup(
                        "<p><strong>Hệ thống phát hiện %s sản phẩm "
                        "dưới mức tồn tối thiểu.</strong></p>"
                        "<p>Đã lập %s. Vui lòng kiểm tra "
                        "và thực hiện quy trình duyệt.</p>"
                    ) % (proposal.line_count, proposal.display_name),
                )

    def action_refresh_lines(self):
        """Cập nhật lại số liệu tồn kho của phiếu Nháp trước khi gửi duyệt."""
        self._gs25_lock_records()

        for proposal in self:
            if not proposal.can_edit_draft:
                raise AccessError(
                    "Chỉ cập nhật số liệu cho phiếu Nháp của bạn."
                )

            candidates = {
                vals["product_id"]: vals
                for vals in proposal._gs25_get_replenishment_candidates_for_refresh()
            }
            lines = proposal.line_ids.sudo().with_context(gs25_proposal_line_internal=True)

            for line in lines:
                vals = candidates.get(line.product_id.id)

                if vals:
                    line.write(vals)
                else:
                    line.unlink()

            # Cập nhật phiếu cùng giao dịch để lần gửi đồng thời đọc lại các dòng.
            proposal._gs25_write_internal({"write_date": fields.Datetime.now()})
            proposal.message_post(body="Đã cập nhật lại số liệu tồn kho.")

        return True

    def _gs25_get_replenishment_candidates_for_refresh(self):
        """Tính lại đề xuất, không coi sản phẩm của chính phiếu này là đang chờ."""
        self.ensure_one()
        return self.with_context(
            gs25_skip_pending_proposal=self.id,
        )._gs25_get_replenishment_candidates(self.company_id)

    # 9. GỬI QUẢN LÝ DUYỆT
    def action_submit(self):
        self._gs25_lock_records()

        for proposal in self:
            if proposal.state != "draft":
                raise ValidationError(
                    "Chỉ có thể gửi phiếu đang ở trạng thái Nháp."
                )

            if not proposal.can_edit_draft:
                raise AccessError(
                    "Chỉ người lập hoặc quản lý mới được gửi phiếu đề xuất."
                )

            if not proposal.line_ids:
                raise ValidationError(
                    "Phiếu đề xuất chưa có sản phẩm nào.\n\n"
                    "Vui lòng kiểm tra lại tồn kho trước khi gửi quản lý."
                )

        for proposal in self:
            name = proposal.name
            if not name:
                name = self.env.ref(
                    "gs25_replenishment.seq_gs25_replenishment_proposal"
                ).sudo().next_by_id()
                if not name:
                    raise ValidationError("Không thể sinh mã phiếu đề xuất.")

            now = fields.Datetime.now()
            resubmitting = bool(proposal.submitted_date)
            values = {
                "state": "waiting",
                "name": name,
                "submitted_date": proposal.submitted_date or now,
            }
            if resubmitting:
                values.update(resubmitted_date=now, approved_by_id=False, approved_date=False)
            proposal._gs25_write_internal(values)
            if resubmitting:
                proposal.message_post(
                    body="Đã gửi lại phiếu để quản lý duyệt.",
                    message_type="comment", subtype_xmlid="mail.mt_note",
                )

            proposal._gs25_notify_users(
                proposal._gs25_get_group_users(
                    self._gs25_manager_group, exclude_current=False,
                ),
                "GS25 - Phiếu đề xuất %s chờ duyệt" % proposal.name,
                Markup(
                    "<p><strong>Phiếu đề xuất %s cần quản lý duyệt</strong></p>"
                    "<p>Người lập: %s<br/>Số sản phẩm: %s<br/>"
                    "Tổng số lượng đề xuất: %s</p>"
                ) % (
                    proposal.name,
                    proposal.requested_by_id.name,
                    proposal.line_count,
                    proposal.suggested_qty_summary,
                ),
            )

        return True

    # 10. A09. QUẢN LÝ XÁC NHẬN ĐỀ XUẤT
    def action_approve(self):
        self._gs25_lock_records()
        self._gs25_check_manager(
            "Chỉ quản lý cửa hàng mới được duyệt phiếu đề xuất."
        )

        for proposal in self:
            if proposal.state != "waiting":
                raise ValidationError(
                    "Chỉ có thể duyệt phiếu đang chờ quản lý."
                )

            proposal.line_ids._gs25_check_approved_qty()

            if not proposal.line_ids.filtered(
                lambda line: float_compare(
                    line.approved_qty, 0,
                    precision_rounding=line.uom_id.rounding,
                ) > 0
            ):
                raise ValidationError(
                    "Tất cả sản phẩm đều có số lượng duyệt bằng 0.\n\n"
                    "Nếu không cần đặt hàng, vui lòng chọn Từ chối đề xuất."
                )

            proposal._gs25_write_internal({
                "state": "approved",
                "approved_by_id": self.env.uid,
                "approved_date": fields.Datetime.now(),
            })
            proposal._gs25_notify_requester(
                "đã được duyệt",
                Markup("<p>Tổng số lượng đã duyệt: %s<br/>Số dòng điều chỉnh: %s</p>")
                % (proposal.approved_qty_summary, proposal.adjusted_line_count),
            )

        return True

    def action_open_reject_wizard(self):
        self.ensure_one()
        self.check_access("write")
        self._gs25_check_manager(
            "Chỉ quản lý cửa hàng mới được từ chối phiếu đề xuất."
        )

        if self.state != "waiting":
            raise ValidationError("Chỉ từ chối phiếu đang chờ quản lý duyệt.")

        return {
            "type": "ir.actions.act_window",
            "name": "Từ chối đề xuất",
            "res_model": "gs25.replenishment.reject.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_proposal_id": self.id},
        }

    def _gs25_reject(self, reason):
        self.ensure_one()
        self._gs25_lock_records()
        self._gs25_check_manager(
            "Chỉ quản lý cửa hàng mới được từ chối phiếu đề xuất."
        )

        if self.state != "waiting":
            raise ValidationError("Chỉ từ chối phiếu đang chờ quản lý duyệt.")

        reason = (reason or "").strip()

        if not reason:
            raise ValidationError("Vui lòng nhập lý do từ chối đề xuất.")

        self._gs25_write_internal({
            "state": "rejected",
            "reject_reason": reason,
            "rejected_by_id": self.env.uid,
            "rejected_date": fields.Datetime.now(),
        })
        self.message_post(
            body=Markup("Đã từ chối phiếu. Lý do: %s") % reason,
            message_type="comment", subtype_xmlid="mail.mt_note",
        )
        self._gs25_notify_requester(
            "bị từ chối",
            Markup("<p>Lý do: %s</p>") % reason,
        )
        return True

    def _gs25_open_lifecycle_wizard(self, operation, title):
        return {
            "type": "ir.actions.act_window",
            "name": title,
            "res_model": "gs25.replenishment.lifecycle.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_proposal_id": self.id, "default_operation": operation},
        }

    def _gs25_check_return(self):
        self._gs25_check_manager("Chỉ quản lý cửa hàng mới được trả phiếu bổ sung.")
        if self.state != "waiting":
            raise ValidationError("Chỉ trả bổ sung phiếu đang chờ quản lý duyệt.")

    def action_open_return_wizard(self):
        self.ensure_one()
        self.check_access("write")
        self._gs25_check_return()
        return self._gs25_open_lifecycle_wizard("return", "Trả bổ sung")

    def _gs25_return_for_update(self, reason):
        self.ensure_one()
        self._gs25_lock_records()
        self._gs25_check_return()
        reason = (reason or "").strip()
        if not reason:
            raise ValidationError("Vui lòng nhập lý do trả bổ sung.")

        self._gs25_write_internal({
            "state": "draft",
            "returned_by_id": self.env.uid,
            "returned_date": fields.Datetime.now(),
            "return_reason": reason,
            "approved_by_id": False,
            "approved_date": False,
        })
        self.message_post(
            body=Markup("Đã trả phiếu để bổ sung. Lý do: %s") % reason,
            message_type="comment", subtype_xmlid="mail.mt_note",
        )
        self._gs25_notify_requester(
            "được trả bổ sung",
            Markup("<p>Lý do: %s</p>") % reason,
        )

    def _gs25_check_cancel(self):
        if not self._gs25_can_cancel(self._gs25_is_manager()):
            raise AccessError(
                "Bạn không được hủy phiếu này ở trạng thái hiện tại "
                "hoặc phiếu đã có chứng từ cung ứng."
            )

    def action_cancel(self):
        self.ensure_one()
        self.check_access("write")
        self._gs25_check_cancel()
        return self._gs25_open_lifecycle_wizard("cancel", "Hủy phiếu")

    def _gs25_cancel(self, reason):
        self.ensure_one()
        self._gs25_lock_records()
        self._gs25_check_cancel()
        reason = (reason or "").strip()
        if not reason:
            raise ValidationError("Vui lòng nhập lý do hủy phiếu.")

        self._gs25_write_internal({
            "state": "cancelled",
            "cancelled_by_id": self.env.uid,
            "cancelled_date": fields.Datetime.now(),
            "cancel_reason": reason,
        })
        self.message_post(
            body=Markup("Đã hủy phiếu. Lý do: %s") % reason,
            message_type="comment", subtype_xmlid="mail.mt_note",
        )

    def _gs25_notify_requester(self, result, extra_body):
        self.ensure_one()

        if self.source == "cron":
            users = self._gs25_get_group_users(
                self._gs25_manager_group, exclude_current=False,
            )
        else:
            users = self.requested_by_id.filtered(
                lambda user: user.active and not user.share
                and self.with_user(user).has_access("read")
            )

        body = Markup(
            "<p><strong>Phiếu đề xuất %s %s</strong></p>"
            "<p>Quản lý: %s</p>"
        ) % (self.name, result, self.env.user.name) + extra_body

        return self._gs25_notify_users(
            users,
            "GS25 - Phiếu đề xuất %s %s" % (self.name, result),
            body,
        )

    # 11. A10. TẠO ĐƠN ĐẶT HÀNG ĐIỆN TỬ
    def action_create_supply_order(self):
        self.ensure_one()
        self._gs25_lock_records()
        self._gs25_check_manager(
            "Chỉ quản lý cửa hàng mới được tạo đơn đặt hàng."
        )
        if self.state != "approved" or self.picking_ids:
            raise ValidationError("Chỉ đặt hàng cho phiếu đã duyệt và chưa có chứng từ.")

        store, central = self.company_id._gs25_check_supply_config()
        if store != self.warehouse_id:
            raise ValidationError("Kho cửa hàng đã thay đổi. Vui lòng lập đề xuất mới.")
        self.env.cr.execute(
            "SELECT pg_advisory_xact_lock(%s, %s)",
            (250001, self.company_id.id),
        )
        lines = self.line_ids.filtered(lambda line: line.approved_qty > 0)
        if not lines:
            raise ValidationError("Không có sản phẩm nào để đặt hàng.")
        lines._gs25_check_approved_qty()
        products = lines.product_id
        forecasts = store._gs25_qualified_forecast(products, lock=True)
        source = central._gs25_qualified_stock(products, supply=True, lock=True)
        allocations = central._gs25_qualified_allocations(products, source)
        orderpoints = lines.orderpoint_id
        store._gs25_lock_stock_rows(orderpoints)
        availability = {product.id: sum(qty for _quant, qty in allocations[product.id]) for product in products}
        decisions = self._gs25_replenishment_decisions(orderpoints, self.company_id, store, forecasts, availability)
        procurements = []
        Procurement = self.env["stock.rule"].Procurement
        for line in lines:
            op = line.orderpoint_id
            if (not op or op.company_id != self.company_id
                    or op.location_id != store.lot_stock_id
                    or op.product_id != line.product_id or op.trigger != "manual"):
                raise ValidationError("Quy tắc tái đặt hàng không còn hợp lệ.")
            rounding = line.uom_id.rounding
            available = availability[line.product_id.id]
            if float_compare(line.approved_qty, available, precision_rounding=rounding) > 0:
                raise ValidationError("Kho tổng không đủ hàng: %s." % line.product_id.display_name)
            decision = decisions[op.id]
            self._gs25_check_replenishment_decision(line, decision)
            if float_compare(decision["quantity"], 0, precision_rounding=rounding) <= 0:
                raise ValidationError("Nhu cầu đã thay đổi: %s. Vui lòng lập đề xuất mới." % line.product_id.display_name)
            values = op._prepare_procurement_values()
            values.update({
                "gs25_proposal_id": self.id,
                "gs25_proposal_line_id": line.id,
            })
            procurements.append(Procurement(
                line.product_id, line.approved_qty, line.uom_id,
                store.lot_stock_id, self.name, self.name, self.company_id, values,
            ))
        self.env["stock.rule"].run(procurements)
        self.invalidate_recordset(["picking_ids"])
        if not self.picking_ids:
            raise ValidationError("Không tạo được chứng từ cung ứng liên kho.")
        dispatches = self.picking_ids.sudo()._gs25_dx_dispatches().filtered(
            lambda picking: picking.picking_type_id == central.out_type_id and picking.state not in ("done", "cancel")
        )
        if not dispatches:
            raise ValidationError("Không tìm thấy phiếu xuất DW để giữ hàng đủ điều kiện.")
        moves = dispatches.move_ids.filtered(lambda move: move.state not in ("done", "cancel"))
        moves._do_unreserve()
        for move in moves.sorted("id"):
            product = move.product_id
            plan, assigned = central._gs25_take_qualified_stock(product, allocations[product.id], move.product_qty)
            if product.uom_id.compare(assigned, move.product_qty):
                raise ValidationError("Kho tổng không đủ tồn hợp lệ: %s." % product.display_name)
            central._gs25_reserve_qualified_move(move, plan)
            central._gs25_check_qualified_move_plan(move, plan)
        self._gs25_write_internal({"state": "ordered"})
        self.message_post(body="Đã tạo yêu cầu cung ứng liên kho.")
        self._gs25_notify_users(
            self._gs25_get_group_users(
                self._gs25_central_group, exclude_current=False,
            ),
            "GS25 - Yêu cầu cung ứng mới %s" % self.name,
            Markup(
                "<p><strong>Phiếu %s đã được xác nhận đặt hàng.</strong></p>"
                "<p>Kho tổng: %s<br/>Kho nhận: %s<br/>"
                "Tổng số lượng đã duyệt: %s</p>"
                "<p>Vui lòng kiểm tra chứng từ cung ứng liên quan.</p>"
            ) % (self.name, central.display_name, store.display_name,
                 self.approved_qty_summary),
        )
        return self.action_view_supply_order()

    def action_view_supply_order(self):
        self.ensure_one()
        self.check_access("read")
        return {
            "type": "ir.actions.act_window",
            "name": "Chứng từ cung ứng",
            "res_model": "stock.picking",
            "domain": [("id", "in", self.picking_ids.ids)],
            "view_mode": "list,form",
            "target": "current",
        }
class GS25ReplenishmentProposalLine(models.Model):
    _name = "gs25.replenishment.proposal.line"
    _description = "Dòng đề xuất đặt hàng bổ sung GS25"
    _order = "proposal_id desc, product_id, id"

    _unique_product = models.Constraint(
        "UNIQUE(proposal_id, product_id)",
        "Mỗi sản phẩm chỉ xuất hiện một lần trên phiếu đề xuất.",
    )

    proposal_id = fields.Many2one(
        "gs25.replenishment.proposal",
        string="Phiếu đề xuất",
        required=True,
        ondelete="cascade",
        index=True,
    )

    proposal_state = fields.Selection(
        related="proposal_id.state",
        string="Trạng thái phiếu",
        store=True,
    )

    company_id = fields.Many2one(
        related="proposal_id.company_id",
        store=True,
    )

    proposal_date = fields.Datetime(
        related="proposal_id.proposal_date",
        store=True,
        string="Ngày đề xuất",
    )

    product_id = fields.Many2one(
        "product.product",
        string="Sản phẩm",
        required=True,
        readonly=True,
        index=True,
    )

    uom_id = fields.Many2one(
        "uom.uom",
        related="product_id.uom_id",
        string="Đơn vị",
    )

    product_search_name = fields.Char(related="product_id.name", compute_sudo=False)
    product_search_code = fields.Char(related="product_id.default_code", compute_sudo=False)
    product_search_barcode = fields.Char(related="product_id.barcode", compute_sudo=False)

    orderpoint_id = fields.Many2one(
        "stock.warehouse.orderpoint",
        string="Mức tồn áp dụng",
        readonly=True,
        ondelete="set null",
    )

    # 1. A05. SỐ LIỆU TỒN KHO TẠI THỜI ĐIỂM KIỂM TRA
    qualified_snapshot = fields.Boolean(string="Đã tính tồn đủ điều kiện", readonly=True)
    on_hand_qty = fields.Float(string="Tồn vật lý", digits="Product Unit", readonly=True)
    eligible_on_hand_qty = fields.Float(string="Tồn đủ điều kiện", digits="Product Unit", readonly=True)
    eligible_available_qty = fields.Float(string="Khả dụng đủ điều kiện", digits="Product Unit", readonly=True)
    ineligible_on_hand_qty = fields.Float(string="Tồn không đủ điều kiện", digits="Product Unit", readonly=True)
    incoming_qty = fields.Float(string="Sắp nhập", digits="Product Unit", readonly=True)
    outgoing_qty = fields.Float(string="Sắp xuất", digits="Product Unit", readonly=True)
    forecast_qty = fields.Float(string="Tồn dự báo", digits="Product Unit", readonly=True)
    min_qty = fields.Float(string="Tồn tối thiểu", digits="Product Unit", readonly=True)
    max_qty = fields.Float(string="Tồn tối đa", digits="Product Unit", readonly=True)
    pack_qty = fields.Float(string="Bội số đặt", digits="Product Unit", readonly=True)
    avg_daily_sales = fields.Float(
        string="Bán TB/ngày",
        digits="Product Unit",
        readonly=True,
    )

    # 2. A06. SỐ LƯỢNG HỆ THỐNG ĐỀ XUẤT
    suggested_qty = fields.Float(
        string="SL đề xuất",
        digits="Product Unit",
        readonly=True,
    )

    # 3. A08. QUẢN LÝ KIỂM TRA VÀ ĐIỀU CHỈNH
    approved_qty = fields.Float(
        string="SL xem xét",
        digits="Product Unit",
    )

    planned_qty_display = fields.Char(
        string="SL dự kiến duyệt", compute="_compute_approval_qty_display",
    )
    approved_qty_display = fields.Char(
        string="SL đã duyệt", compute="_compute_approval_qty_display",
    )

    @api.depends("approved_qty", "proposal_state", "proposal_id.show_approved_qty")
    @api.depends_context("lang")
    def _compute_approval_qty_display(self):
        for line in self:
            planned = line.proposal_state == "waiting"
            approved = line.proposal_id.show_approved_qty
            formatted = formatLang(line.env, line.approved_qty, dp="Product Unit") if planned or approved else False
            line.planned_qty_display = formatted if planned else False
            line.approved_qty_display = formatted if approved else False

    adjust_reason = fields.Char(string="Lý do điều chỉnh")

    is_adjusted = fields.Boolean(
        string="Đã điều chỉnh",
        compute="_compute_is_adjusted",
        store=True,
    )

    source_available_qty = fields.Float(
        string="Khả dụng kho tổng", digits="Product Unit", readonly=True,
    )
    source_shortage_qty = fields.Float(string="Thiếu nguồn kho tổng", digits="Product Unit", readonly=True)

    move_ids = fields.One2many(
        "stock.move", "gs25_proposal_line_id", string="Dịch chuyển hàng",
        readonly=True,
    )

    @api.depends("suggested_qty", "approved_qty", "uom_id")
    def _compute_is_adjusted(self):
        for line in self:
            line.is_adjusted = bool(float_compare(
                line.approved_qty,
                line.suggested_qty,
                precision_rounding=line.uom_id.rounding or 0.01,
            ))

    def _gs25_check_approved_qty(self):
        for line in self:
            rounding = line.uom_id.rounding or 0.01

            if not isfinite(line.approved_qty) or line.approved_qty < 0:
                raise ValidationError(
                    "Số lượng duyệt của %s không hợp lệ."
                    % line.product_id.display_name
                )

            if float_compare(
                line.approved_qty,
                line.uom_id.round(line.approved_qty),
                precision_rounding=rounding,
            ) != 0:
                raise ValidationError(
                    "Số lượng duyệt của %s không phù hợp đơn vị tính."
                    % line.product_id.display_name
                )

            if line.is_adjusted and not (line.adjust_reason or "").strip():
                raise ValidationError(
                    "Bạn chưa nhập lý do điều chỉnh cho sản phẩm %s.\n\n"
                    "Số lượng duyệt (%s) khác số lượng hệ thống đề xuất (%s)."
                    % (
                        line.product_id.display_name,
                        line.approved_qty,
                        line.suggested_qty,
                    )
                )

    @api.constrains("approved_qty")
    def _check_approved_qty_value(self):
        for line in self:
            if not isfinite(line.approved_qty) or line.approved_qty < 0:
                raise ValidationError(
                    "Số lượng duyệt của %s không được âm."
                    % line.product_id.display_name
                )

    supply_move_ids = fields.One2many(
        "stock.move", "gs25_proposal_line_id", string="Dịch chuyển cung ứng",
        readonly=True,
    )

    # 4. KIỂM SOÁT CHỈNH SỬA DÒNG ĐỀ XUẤT
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su or not self.env.context.get("gs25_proposal_internal"):
            raise AccessError(
                "Dòng đề xuất được hệ thống tạo từ kết quả kiểm tra tồn kho."
            )
        return super().create(vals_list)

    def write(self, vals):
        if self.env.su and self.env.context.get("gs25_proposal_line_internal"):
            return super().write(vals)

        if not set(vals).issubset({"approved_qty", "adjust_reason"}):
            raise AccessError(
                "Chỉ được điều chỉnh số lượng duyệt và lý do điều chỉnh."
            )

        is_manager = self.env.user.has_group(
            "gs25_replenishment.group_gs25_replenishment_manager"
        )

        self.proposal_id._gs25_lock_records()
        for line in self:
            if line.proposal_id.state != "waiting" or not is_manager:
                raise AccessError(
                    "Chỉ quản lý được điều chỉnh số lượng "
                    "khi phiếu đang chờ duyệt."
                )

        result = super().write(vals)

        for line in self:
            line.proposal_id.message_post(body=Markup(
                "Điều chỉnh <strong>%s</strong>: SL dự kiến duyệt %s "
                "(hệ thống đề xuất %s). Lý do: %s"
            ) % (
                line.product_id.display_name,
                line.approved_qty,
                line.suggested_qty,
                line.adjust_reason or "-",
            ))

        return result

    def unlink(self):
        if self.env.su and self.env.context.get("gs25_proposal_line_internal"):
            return super().unlink()

        self.check_access("unlink")
        proposals = self.proposal_id
        proposals._gs25_lock_records()
        if proposals.filtered(lambda proposal: not proposal.can_edit_draft):
            raise AccessError(
                "Chỉ được bỏ sản phẩm khỏi phiếu đề xuất ở trạng thái Nháp."
            )
        result = super().unlink()
        # Đánh dấu thay đổi trên phiếu để thao tác gửi đồng thời phải đọc lại.
        proposals._gs25_write_internal({"write_date": fields.Datetime.now()})
        return result
