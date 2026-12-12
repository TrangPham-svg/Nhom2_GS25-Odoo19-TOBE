from collections import defaultdict

from odoo import fields, models, tools
from odoo.exceptions import UserError
from odoo.tools import SQL


def _selection(model, field):
    return lambda record: record.env[model]._fields[field]._description_selection(record.env)


class ReceivingReport(models.AbstractModel):
    _name = "gs25.receiving.report"
    _description = "Báo cáo nhập kho GS25"
    _auto = False
    _log_access = False

    company_id = fields.Many2one("res.company", string="Công ty")
    warehouse_id = fields.Many2one("stock.warehouse", string="Cửa hàng")

    def _gs25_create_view(self, query):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(SQL("CREATE VIEW %s AS (%s)", SQL.identifier(self._table), query))

    def _read_group_select(self, aggregate_spec, query):
        name, _, operation = aggregate_spec.partition(":")
        field = self._fields.get(name)
        if operation and field and field.type in ("integer", "float") and not field.aggregator:
            raise UserError("Báo cáo không tổng hợp trường này. Hãy xem số liệu theo từng đơn vị.")
        return super()._read_group_select(aggregate_spec, query)


class ReceiptReport(models.Model):
    _name = "gs25.receiving.report.receipt"
    _inherit = "gs25.receiving.report"
    _auto = False
    _description = "Tổng quan nhập kho GS25"
    _rec_name = "picking_id"
    _order = "scheduled_date desc, id desc"
    _depends = {
        "stock.picking": ["gs25_receipt_scope", "gs25_proposal_id", "picking_type_id", "company_id", "scheduled_date",
                          "gs25_received_at", "date_done", "gs25_received_by", "gs25_inventory_posted_by", "state",
                          "gs25_receiving_state", "gs25_count_state", "gs25_count_revision", "gs25_quality_state",
                          "gs25_quality_revision"],
        "stock.picking.type": ["warehouse_id"],
        "stock.warehouse": ["gs25_store_scope", "company_id"],
        "gs25.replenishment.proposal": ["name"],
        "gs25.receiving.exception": ["picking_id", "kind", "state", "count_revision", "quality_revision"],
    }

    picking_id = fields.Many2one("stock.picking", string="Phiếu nhập")
    dx_name = fields.Char(string="Mã DX")
    scheduled_date = fields.Datetime(string="Ngày dự kiến")
    received_at = fields.Datetime(string="Tiếp nhận lúc")
    done_at = fields.Datetime(string="Hoàn tất chứng từ nhập")
    received_by = fields.Many2one("res.users", string="Người tiếp nhận")
    posted_by = fields.Many2one("res.users", string="Người ghi nhận nhập")
    state = fields.Selection(_selection("stock.picking", "state"), string="Trạng thái phiếu kho")
    receiving_state = fields.Selection(_selection("stock.picking", "gs25_receiving_state"), string="Tiến độ tiếp nhận")
    count_state = fields.Selection(related="picking_id.gs25_count_state", compute_sudo=False)
    quality_state = fields.Selection(related="picking_id.gs25_quality_state", compute_sudo=False)
    receipt_count = fields.Integer(string="Số phiếu nhập")
    sl_count = fields.Integer(string="Số phiếu có sai lệch")
    kd_count = fields.Integer(string="Số phiếu có hàng không đạt / chờ xác minh")

    def init(self):
        self._gs25_create_view(SQL("""
            SELECT p.id, p.id AS picking_id, p.company_id, t.warehouse_id, dx.name AS dx_name,
                   p.scheduled_date, p.gs25_received_at AS received_at, p.date_done AS done_at,
                   p.gs25_received_by AS received_by, p.gs25_inventory_posted_by AS posted_by,
                   p.state, p.gs25_receiving_state AS receiving_state, 1 AS receipt_count,
                   (EXISTS (SELECT 1 FROM gs25_receiving_exception e
                            WHERE e.picking_id = p.id AND e.kind = 'sl' AND e.state != 'cancelled'
                              AND p.gs25_count_state = 'confirmed'
                              AND e.count_revision = p.gs25_count_revision))::integer AS sl_count,
                   (EXISTS (SELECT 1 FROM gs25_receiving_exception e
                            WHERE e.picking_id = p.id AND e.kind = 'kd' AND e.state != 'cancelled'
                              AND p.gs25_quality_state = 'confirmed'
                              AND e.quality_revision = p.gs25_quality_revision))::integer AS kd_count
              FROM stock_picking p
              JOIN stock_picking_type t ON t.id = p.picking_type_id
              JOIN stock_warehouse w ON w.id = t.warehouse_id AND w.company_id = p.company_id
              LEFT JOIN gs25_replenishment_proposal dx ON dx.id = p.gs25_proposal_id
             WHERE p.gs25_receipt_scope AND w.gs25_store_scope
        """))


class CountReport(models.Model):
    _name = "gs25.receiving.report.count"
    _inherit = "gs25.receiving.report"
    _auto = False
    _description = "Sai lệch số lượng nhập kho GS25"
    _rec_name = "picking_id"
    _order = "counted_at desc, id desc"
    _depends = {
        "gs25.receiving.report.receipt": [],
        "gs25.receiving.count.line": ["picking_id", "revision", "counted_at", "actual_product_id", "uom_id", "result",
                                     "difference_qty", "counted_qty"],
        "gs25.receiving.exception.line": ["exception_id", "count_line_id", "revision"],
    }

    count_id = fields.Many2one("gs25.receiving.count.line", string="Dòng kiểm đếm")
    picking_id = fields.Many2one("stock.picking", string="Phiếu nhập")
    dispatch_id = fields.Many2one(related="count_id.dispatch_id", compute_sudo=False)
    lot_id = fields.Many2one(related="count_id.source_lot_id", compute_sudo=False)
    counted_at = fields.Datetime(string="Xác nhận kiểm đếm lúc")
    revision = fields.Integer(string="Lần kiểm đếm", aggregator=None)
    is_current = fields.Boolean(string="Phiên bản hiện hành")
    expected_product_id = fields.Many2one(related="count_id.expected_product_id", compute_sudo=False)
    product_id = fields.Many2one("product.product", string="Sản phẩm thực nhận")
    expected_uom_id = fields.Many2one(related="count_id.expected_uom_id", compute_sudo=False)
    uom_id = fields.Many2one("uom.uom", string="Đơn vị thực nhận")
    ordered_qty = fields.Float(related="count_id.ordered_qty", compute_sudo=False, aggregator=None,
                               string="Đặt trên DX (tham chiếu)")
    shipped_qty = fields.Float(related="count_id.shipped_qty", compute_sudo=False, aggregator=None)
    counted_qty = fields.Float(related="count_id.counted_qty", compute_sudo=False, aggregator=None)
    result = fields.Selection(_selection("gs25.receiving.count.line", "result"), string="Kết quả kiểm đếm")
    shortage_qty = fields.Float(string="Thiếu (đơn vị dự kiến)", digits="Product Unit", aggregator=None)
    excess_qty = fields.Float(string="Thừa", digits="Product Unit", aggregator=None)
    wrong_qty = fields.Float(string="Giao sai", digits="Product Unit", aggregator=None)
    extra_qty = fields.Float(string="Ngoài danh sách", digits="Product Unit", aggregator=None)
    case_id = fields.Many2one("gs25.receiving.exception", string="Hồ sơ SL")
    case_state = fields.Selection(related="case_id.state", compute_sudo=False)
    case_revision = fields.Integer(string="Phiên bản hồ sơ SL", aggregator=None)

    def init(self):
        self._gs25_create_view(SQL("""
            SELECT c.id, c.id AS count_id, r.company_id, r.warehouse_id, c.picking_id, c.counted_at,
                   c.revision, (p.gs25_count_state = 'confirmed' AND c.revision = p.gs25_count_revision) AS is_current,
                   c.actual_product_id AS product_id, c.uom_id, c.result,
                   CASE WHEN c.result = 'shortage' THEN abs(c.difference_qty) ELSE 0 END AS shortage_qty,
                   CASE WHEN c.result = 'excess' THEN abs(c.difference_qty) ELSE 0 END AS excess_qty,
                   CASE WHEN c.result = 'wrong' THEN c.counted_qty ELSE 0 END AS wrong_qty,
                   CASE WHEN c.result = 'extra' THEN c.counted_qty ELSE 0 END AS extra_qty,
                   history.exception_id AS case_id, history.revision AS case_revision
              FROM gs25_receiving_count_line c
              JOIN gs25_receiving_report_receipt r ON r.id = c.picking_id
              JOIN stock_picking p ON p.id = c.picking_id
              LEFT JOIN LATERAL (
                   SELECT l.exception_id, l.revision
                     FROM gs25_receiving_exception_line l
                     JOIN gs25_receiving_exception e ON e.id = l.exception_id AND e.kind = 'sl'
                    WHERE l.count_line_id = c.id
                 ORDER BY l.revision DESC, l.id DESC LIMIT 1
              ) history ON TRUE
             WHERE c.counted_at IS NOT NULL
        """))


class QualityReport(models.Model):
    _name = "gs25.receiving.report.quality"
    _inherit = "gs25.receiving.report"
    _auto = False
    _description = "Chất lượng hàng nhập GS25"
    _rec_name = "picking_id"
    _order = "checked_at desc, id desc"
    _depends = {
        "gs25.receiving.report.receipt": [],
        "gs25.receiving.quality.line": ["count_line_id", "picking_id", "checked_at", "revision", "accepted_qty",
                                       "rejected_qty", "lot_check", "explicit_split", "explicit_verification_qty"],
        "gs25.receiving.count.line": ["actual_product_id", "uom_id", "revision", "result"],
        "gs25.receiving.exception.line": ["exception_id", "quality_line_id", "revision"],
    }

    quality_id = fields.Many2one("gs25.receiving.quality.line", string="Dòng QC")
    picking_id = fields.Many2one("stock.picking", string="Phiếu nhập")
    product_id = fields.Many2one("product.product", string="Sản phẩm")
    uom_id = fields.Many2one("uom.uom", string="Đơn vị")
    lot_id = fields.Many2one(related="quality_id.lot_id", compute_sudo=False)
    observed_lot = fields.Char(related="quality_id.observed_lot", compute_sudo=False)
    expiration = fields.Datetime(related="quality_id.expiration_snapshot", compute_sudo=False)
    checked_at = fields.Datetime(string="Xác nhận QC lúc")
    checked_by = fields.Many2one(related="quality_id.checked_by", compute_sudo=False)
    revision = fields.Integer(string="Lần QC", aggregator=None)
    is_current = fields.Boolean(string="Phiên bản hiện hành")
    inspected_qty = fields.Float(string="Đã kiểm tra", digits="Product Unit", aggregator=None)
    accepted_qty = fields.Float(string="Đạt", digits="Product Unit", aggregator=None)
    rejected_qty = fields.Float(string="Không đạt", digits="Product Unit", aggregator=None)
    pending_qty = fields.Float(string="Chờ xác minh", digits="Product Unit", aggregator=None)
    result_display = fields.Selection(related="quality_id.result_display", compute_sudo=False)
    reason_ids = fields.Many2many(related="quality_id.reason_ids", compute_sudo=False)
    case_id = fields.Many2one("gs25.receiving.exception", string="Hồ sơ KĐ")

    def init(self):
        self._gs25_create_view(SQL("""
            SELECT q.id, q.id AS quality_id, r.company_id, r.warehouse_id, q.picking_id, q.checked_at,
                   q.revision, (p.gs25_quality_state = 'confirmed' AND q.revision = p.gs25_quality_revision
                            AND c.revision = p.gs25_count_revision) AS is_current,
                   c.actual_product_id AS product_id, c.uom_id,
                   q.accepted_qty + q.rejected_qty AS inspected_qty, q.accepted_qty,
                   q.rejected_qty - flags.pending_qty AS rejected_qty,
                   flags.pending_qty, history.exception_id AS case_id
              FROM gs25_receiving_quality_line q
              JOIN gs25_receiving_count_line c ON c.id = q.count_line_id
              JOIN gs25_receiving_report_receipt r ON r.id = q.picking_id
              JOIN stock_picking p ON p.id = q.picking_id
              CROSS JOIN LATERAL (
                   SELECT CASE WHEN q.explicit_split THEN q.explicit_verification_qty
                               WHEN q.lot_check IN ('pending', 'wrong', 'missing') OR c.result IN ('wrong', 'extra')
                               THEN q.rejected_qty ELSE 0 END AS pending_qty
              ) flags
              LEFT JOIN LATERAL (
                   SELECT l.exception_id FROM gs25_receiving_exception_line l
                    WHERE l.quality_line_id = q.id ORDER BY l.revision DESC, l.id DESC LIMIT 1
              ) history ON TRUE
             WHERE q.checked_at IS NOT NULL
        """))


class QualityRateReport(models.Model):
    _name = "gs25.receiving.report.quality.rate"
    _inherit = "gs25.receiving.report"
    _auto = False
    _description = "Tỷ lệ đạt QC GS25 theo tháng và đơn vị"
    _rec_name = "product_id"
    _order = "month desc, id desc"
    _depends = {"gs25.receiving.report.quality": []}

    month = fields.Date(string="Tháng QC (giờ Việt Nam)")
    product_id = fields.Many2one("product.product", string="Sản phẩm")
    uom_id = fields.Many2one("uom.uom", string="Đơn vị")
    inspected_qty = fields.Float(string="Đã kiểm tra", digits="Product Unit", aggregator=None)
    accepted_qty = fields.Float(string="Đạt", digits="Product Unit", aggregator=None)
    acceptance_rate = fields.Float(string="Tỷ lệ đạt (%)", digits=(16, 2), aggregator=None)

    def init(self):
        self._gs25_create_view(SQL("""
            SELECT min(id) AS id, company_id, warehouse_id, product_id, uom_id,
                   date_trunc('month', checked_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS month,
                   sum(inspected_qty) AS inspected_qty, sum(accepted_qty) AS accepted_qty,
                   100.0 * sum(accepted_qty) / nullif(sum(inspected_qty), 0) AS acceptance_rate
              FROM gs25_receiving_report_quality
             WHERE is_current
          GROUP BY company_id, warehouse_id, product_id, uom_id, month
            HAVING sum(inspected_qty) > 0
        """))


class ExceptionReport(models.Model):
    _name = "gs25.receiving.report.exception"
    _inherit = "gs25.receiving.report"
    _auto = False
    _description = "Tiến độ ngoại lệ và SLA GS25"
    _rec_name = "case_id"
    _order = "overdue desc, forwarded_at desc, id desc"
    _depends = {
        "gs25.receiving.report.receipt": [],
        "gs25.receiving.exception": ["revision", "store_warehouse_id", "forwarded_at", "response_due_at",
                                     "resolution_due_at", "dw_responded_at", "company_id"],
        "gs25.receiving.exception.line": ["exception_id", "revision", "product_id"],
    }

    line_id = fields.Many2one("gs25.receiving.exception.line", string="Nghĩa vụ")
    case_id = fields.Many2one("gs25.receiving.exception", string="Hồ sơ SL/KĐ")
    kind = fields.Selection(_selection("gs25.receiving.exception", "kind"), string="Loại hồ sơ")
    state = fields.Selection(_selection("gs25.receiving.exception", "state"), string="Trạng thái hồ sơ")
    product_id = fields.Many2one("product.product", string="Sản phẩm")
    lot_id = fields.Many2one(related="line_id.lot_id", compute_sudo=False)
    uom_id = fields.Many2one(related="line_id.uom_id", compute_sudo=False)
    forwarded_at = fields.Datetime(string="Chuyển DW lúc")
    dw_received_at = fields.Datetime(related="case_id.dw_received_at", compute_sudo=False)
    dw_responded_at = fields.Datetime(related="case_id.dw_responded_at", compute_sudo=False)
    agreed_at = fields.Datetime(related="case_id.agreed_at", compute_sudo=False)
    execution_started_at = fields.Datetime(related="case_id.execution_started_at", compute_sudo=False)
    closed_at = fields.Datetime(related="case_id.closed_at", compute_sudo=False)
    response_due_at = fields.Datetime(string="Hạn phản hồi")
    resolution_due_at = fields.Datetime(string="Hạn xử lý")
    overdue = fields.Boolean(string="Quá hạn")
    quantity = fields.Float(related="line_id.quantity", compute_sudo=False, aggregator=None)
    isolated_qty = fields.Float(related="line_id.isolated_qty", compute_sudo=False, aggregator=None)
    posted_isolation_qty = fields.Float(related="line_id.posted_isolation_qty", compute_sudo=False, aggregator=None)
    agreed_qty = fields.Float(related="line_id.agreed_qty", compute_sudo=False, aggregator=None)
    executed_qty = fields.Float(related="line_id.executed_qty", compute_sudo=False, aggregator=None)
    remaining_qty = fields.Float(related="line_id.remaining_qty", compute_sudo=False, aggregator=None)
    plans = fields.Char(compute="_compute_progress", string="Phương án đã thống nhất")
    documents = fields.Char(compute="_compute_progress", string="Chứng từ thực hiện")

    def _compute_progress(self):
        labels = dict(self.env["gs25.receiving.exception.plan"]._fields["method"]._description_selection(self.env))
        for report in self:
            plans = report.line_id.plan_ids
            agreed = plans.filtered(lambda plan: plan.agreed_at and (plan.state != "superseded" or plan.executed_qty))
            report.plans = ", ".join(sorted({labels[plan.method] for plan in agreed}))
            names = set()
            for records in (plans.execution_picking_id | plans.replacement_receipt_id, plans.execution_scrap_id):
                if records.has_access("read"):
                    names.update(records.mapped("display_name"))
            report.documents = ", ".join(sorted(names))

    def init(self):
        self._gs25_create_view(SQL("""
            SELECT l.id, l.id AS line_id, e.id AS case_id, e.company_id, r.warehouse_id, e.kind, e.state,
                   l.product_id, e.forwarded_at, e.response_due_at, e.resolution_due_at,
                   e.state NOT IN ('closed', 'cancelled') AND coalesce(
                       (e.dw_responded_at IS NULL AND e.response_due_at < (statement_timestamp() AT TIME ZONE 'UTC'))
                       OR e.resolution_due_at < (statement_timestamp() AT TIME ZONE 'UTC'), FALSE) AS overdue
              FROM gs25_receiving_exception_line l
              JOIN gs25_receiving_exception e ON e.id = l.exception_id AND l.revision = e.revision
              JOIN gs25_receiving_report_receipt r ON r.id = e.picking_id AND r.warehouse_id = e.store_warehouse_id
        """))


class QuarantineReport(models.Model):
    _name = "gs25.receiving.report.quarantine"
    _inherit = "gs25.receiving.report"
    _auto = False
    _description = "Tồn thực tế tại vị trí cách ly GS25"
    _rec_name = "product_id"
    _order = "isolation_at, id"
    _depends = {
        "gs25.receiving.report.receipt": [],
        "gs25.receiving.exception": ["revision", "name", "company_id"],
        "gs25.receiving.exception.line": ["exception_id", "revision", "isolation_picking_id", "product_id", "lot_id",
                                         "quantity", "overlap_status"],
        "gs25.receiving.exception.plan": ["line_id", "executed_qty"],
        "gs25.receiving.quarantine.config": ["company_id", "root_id"],
        "stock.picking": ["location_dest_id", "gs25_inventory_receipt_id", "gs25_inventory_destination"],
        "stock.warehouse": ["lot_stock_id"],
        "stock.location": ["parent_path", "usage"],
        "stock.quant": ["company_id", "location_id", "product_id", "lot_id", "quantity", "reserved_quantity"],
        "stock.lot": ["expiration_date"],
        "product.product": ["product_tmpl_id"],
        "product.template": ["uom_id"],
    }

    product_id = fields.Many2one("product.product", string="Sản phẩm")
    location_id = fields.Many2one("stock.location", string="Vị trí cách ly")
    lot_id = fields.Many2one("stock.lot", string="Lô")
    expiration = fields.Datetime(string="Hạn sử dụng của lô")
    uom_id = fields.Many2one("uom.uom", string="Đơn vị tồn")
    quantity = fields.Float(string="Tồn Odoo", digits="Product Unit", aggregator=None)
    reserved_qty = fields.Float(string="Giữ chỗ", digits="Product Unit", aggregator=None)
    available_qty = fields.Float(string="Khả dụng", digits="Product Unit", aggregator=None)
    isolation_at = fields.Datetime(string="Ngày cách ly có chứng từ của nghĩa vụ còn mở")
    cases = fields.Char(string="Hồ sơ KĐ/SL liên quan")
    dc_sources = fields.Char(compute="_compute_dc_sources", string="Nguồn Date Check")
    obligations = fields.Char(compute="_compute_obligations", string="Còn xử lý theo hồ sơ và đơn vị")

    def _compute_obligations(self):
        matches = self.env["gs25.receiving.exception.line"].search([
            ("isolation_picking_id.location_dest_id", "in", self.location_id.ids),
            ("isolation_picking_id.state", "=", "done"),
            ("product_id", "in", self.product_id.ids), ("exception_id.company_id", "in", self.company_id.ids),
            ("exception_id.state", "not in", ("closed", "cancelled")),
        ])
        labels = defaultdict(list)
        for line in matches:
            case = line.exception_id
            if line.revision == case.revision and line.uom_id.compare(line.remaining_qty, 0) > 0:
                key = (case.company_id.id, line.isolation_picking_id.location_dest_id.id, line.product_id.id, line.lot_id.id)
                labels[key].append(f"{case.display_name} · {line.remaining_qty:g} {line.uom_id.name}")
        for report in self:
            key = (report.company_id.id, report.location_id.id, report.product_id.id, report.lot_id.id)
            report.obligations = " | ".join(labels[key])

    def _compute_dc_sources(self):
        Picking = self.env["stock.picking"]
        by_position = defaultdict(list)
        if "gs25_date_check_id" in Picking._fields:
            transfers = Picking.sudo().search([
                ("company_id", "in", self.company_id.ids), ("location_dest_id", "in", self.location_id.ids),
                ("gs25_date_check_stock_kind", "=", "quarantine"), ("state", "=", "done"),
            ])
            for transfer in transfers:
                record = transfer.gs25_date_check_id
                available = record.quarantine_posted_qty - record.inventory_posted_qty - record.released_qty
                if available > 0:
                    key = (transfer.company_id.id, transfer.location_dest_id.id, record.product_id.id, record.lot_id.id)
                    label = record.display_name if record.with_user(self.env.user).has_access("read") else "Date Check"
                    if label not in by_position[key]:
                        by_position[key].append(label)
        for report in self:
            key = (report.company_id.id, report.location_id.id, report.product_id.id, report.lot_id.id)
            report.dc_sources = " | ".join(by_position[key])

    def init(self):
        self._gs25_create_view(SQL("""
            WITH balances AS (
                SELECT min(q.id) AS id, q.company_id, w.id AS warehouse_id, q.location_id, q.product_id, q.lot_id,
                       sum(q.quantity) AS quantity, sum(q.reserved_quantity) AS reserved_qty
                  FROM stock_quant q
                  JOIN stock_location loc ON loc.id = q.location_id AND loc.usage = 'internal'
                  JOIN stock_warehouse w ON w.company_id = q.company_id AND w.gs25_store_scope
                  JOIN stock_location sale ON sale.id = w.lot_stock_id
                 WHERE NOT starts_with(loc.parent_path, sale.parent_path)
                   AND (EXISTS (
                       SELECT 1 FROM gs25_receiving_quarantine_config cfg
                       JOIN stock_location root ON root.id = cfg.root_id
                       WHERE cfg.company_id = q.company_id AND starts_with(loc.parent_path, root.parent_path)
                   ) OR EXISTS (
                       SELECT 1 FROM stock_picking p
                       JOIN stock_location destination ON destination.id = p.location_dest_id
                       JOIN gs25_receiving_report_receipt r ON r.id = p.gs25_inventory_receipt_id
                       WHERE p.company_id = q.company_id AND p.state = 'done'
                         AND p.gs25_inventory_destination = 'quarantine'
                         AND starts_with(loc.parent_path, destination.parent_path)
                   ))
              GROUP BY q.company_id, w.id, q.location_id, q.product_id, q.lot_id
                HAVING sum(q.quantity) > 0 OR sum(q.reserved_quantity) > 0
            )
            SELECT b.*, lot.expiration_date AS expiration, template.uom_id,
                   greatest(b.quantity - b.reserved_qty, 0) AS available_qty, history.isolation_at, history.cases
              FROM balances b
              JOIN product_product product ON product.id = b.product_id
              JOIN product_template template ON template.id = product.product_tmpl_id
              LEFT JOIN stock_lot lot ON lot.id = b.lot_id
              LEFT JOIN LATERAL (
                   SELECT min(p.date_done) FILTER (WHERE e.state NOT IN ('closed', 'cancelled')
                            AND l.quantity > coalesce(progress.executed_qty, 0)) AS isolation_at,
                          concat_ws(', ',
                              string_agg(DISTINCT coalesce(e.name, 'KĐ chưa cấp mã #' || e.id), ', '),
                              string_agg(DISTINCT coalesce(sl.name, 'SL chưa cấp mã #' || sl.id), ', ')) AS cases
                     FROM gs25_receiving_exception_line l
                     JOIN gs25_receiving_exception e ON e.id = l.exception_id AND e.revision = l.revision
                     JOIN stock_picking p ON p.id = l.isolation_picking_id AND p.state = 'done'
                     LEFT JOIN gs25_receiving_exception sl ON sl.picking_id = e.picking_id AND sl.kind = 'sl'
                         AND l.overlap_status != 'none'
                     LEFT JOIN LATERAL (
                          SELECT sum(plan.executed_qty) AS executed_qty
                            FROM gs25_receiving_exception_plan plan WHERE plan.line_id = l.id
                     ) progress ON TRUE
                    WHERE p.location_dest_id = b.location_id AND e.company_id = b.company_id
                      AND l.product_id = b.product_id AND l.lot_id IS NOT DISTINCT FROM b.lot_id
              ) history ON TRUE
        """))
