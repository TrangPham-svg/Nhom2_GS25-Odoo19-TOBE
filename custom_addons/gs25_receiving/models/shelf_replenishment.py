from collections import defaultdict

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from .receiving_exception import ROLE
from .receiving_line import _check_quantity


PENDING_MOVES = ("waiting", "confirmed", "assigned", "partially_available")
SHELF_SORT_FIELDS = {"need_qty", "transfer_qty"}


def _location_ids(location):
    return {int(node) for node in (location.parent_path or "").split("/") if node}


def _lock_locations(locations):
    ancestors = set().union(*(_location_ids(loc) for loc in locations))
    if ancestors:
        locations.env.cr.execute(
            "SELECT id FROM stock_location WHERE id IN %s ORDER BY id FOR SHARE", (tuple(ancestors),),
        )
    locations.invalidate_recordset()


def _lock_lots(lots):
    if lots:
        lots.flush_recordset()
        lots.env.cr.execute("SELECT id FROM stock_lot WHERE id IN %s ORDER BY id FOR SHARE", (tuple(lots.ids),))
        lots.invalidate_recordset()


def _held_lots(location, products, lots, lock_cases=False):
    env = location.env
    scrap = env["stock.scrap"].search([
        ("company_id", "=", location.company_id.id), ("location_id", "=", location.id),
        ("product_id", "in", products.ids), ("state", "=", "draft"),
    ])
    held = {(rec.product_id.id, rec.lot_id.id or False) for rec in scrap}
    if lots and "gs25.date.check.record" in env:
        # Date Check does not assign a location to an approved proposal.
        # Protect the affected NVT lot until that decision is resolved.
        cases = env["gs25.date.check.record"].search([
            ("lot_id", "in", lots.ids), ("state", "in", ("draft", "waiting", "approved")),
        ])
        if lock_cases and cases:
            cases.flush_recordset()
            env.cr.execute(
                "SELECT id FROM gs25_date_check_record WHERE id IN %s ORDER BY id FOR SHARE", (tuple(cases.ids),),
            )
            cases.invalidate_recordset()
        held.update((case.lot_id.product_id.id, case.lot_id.id) for case in cases
                    if case.state == "approved" and case.proposed_action == "remove")
    return held


def _check_sellable_location(warehouse, location):
    stock = warehouse.lot_stock_id
    if (
        not warehouse.active or not warehouse.gs25_store_scope or not stock.active or not location or not location.active
        or location.usage != "internal" or location.company_id != warehouse.company_id
        or location == stock or stock.id not in _location_ids(location)
    ):
        raise ValidationError("Vị trí phải là vị trí nội bộ đang hoạt động dưới cây Tồn kho NVT cùng công ty.")
    quarantine = location.env["gs25.receiving.quarantine.config"].sudo().search([
        ("company_id", "=", warehouse.company_id.id),
    ])
    ancestors = _location_ids(location)
    if quarantine.root_id.id in ancestors or location.env["stock.picking"].sudo().search_count([
        ("gs25_inventory_destination", "=", "quarantine"), ("state", "=", "done"),
        ("location_dest_id", "in", list(ancestors)),
    ], limit=1):
        raise ValidationError("Kho lưu trữ và kệ không được nằm trong cách ly.")


def _base_unit(uom):
    while uom.relative_uom_id:
        uom = uom.relative_uom_id
    return uom


class ReceivingShelfLayout(models.Model):
    _name = "gs25.receiving.shelf.layout"
    _description = "Vị trí lưu trữ và kệ bán hàng NVT"
    _rec_name = "warehouse_id"
    _check_company_auto = True

    active = fields.Boolean(default=True, string="Hoạt động")
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company, string="Công ty")
    warehouse_id = fields.Many2one("stock.warehouse", required=True, check_company=True, ondelete="restrict",
                                   string="Kho cửa hàng")
    storage_id = fields.Many2one("stock.location", required=True, check_company=True, ondelete="restrict",
                                 string="Kho lưu trữ")
    shelf_id = fields.Many2one("stock.location", required=True, check_company=True, ondelete="restrict",
                               string="Kệ bán hàng")
    _unique_warehouse = models.Constraint("UNIQUE(company_id, warehouse_id)", "Kho đã có cấu hình lưu trữ và kệ.")

    @api.model
    def _gs25_for_warehouse(self, warehouse):
        return self.sudo().search([("warehouse_id", "=", warehouse.id), ("company_id", "=", warehouse.company_id.id)])

    def _gs25_lock(self):
        if self:
            self.flush_recordset()
            self.env.cr.execute(
                "SELECT id FROM gs25_receiving_shelf_layout WHERE id IN %s ORDER BY id FOR NO KEY UPDATE",
                (tuple(self.ids),),
            )
            self.invalidate_recordset()

    def _gs25_touch(self):
        # Make a concurrent planner with an older PostgreSQL snapshot retry after this lock.
        return super(ReceivingShelfLayout, self.sudo()).write({"write_date": fields.Datetime.now()})

    def _gs25_check_layout(self):
        for layout in self:
            warehouse = layout.warehouse_id
            if warehouse.company_id != layout.company_id or layout.company_id._gs25_get_store_warehouse() != warehouse:
                raise ValidationError("Cấu hình kệ chỉ dùng cho kho cửa hàng NVT của công ty.")
            warehouse = warehouse.sudo()
            storage, shelf = layout.storage_id, layout.shelf_id
            _check_sellable_location(warehouse, storage)
            _check_sellable_location(warehouse, shelf)
            if storage.id in _location_ids(shelf) or shelf.id in _location_ids(storage):
                raise ValidationError("Kho lưu trữ và kệ phải là hai vị trí tách biệt.")

    @api.constrains("active", "company_id", "warehouse_id", "storage_id", "shelf_id")
    def _gs25_validate_layout(self):
        self.sudo()._gs25_check_layout()

    def write(self, vals):
        layout_fields = {"active", "company_id", "warehouse_id", "storage_id", "shelf_id"}
        if layout_fields & vals.keys():
            self.check_access("write")
            self._gs25_lock()
            if self.env["stock.picking"].sudo().search_count([
                ("gs25_shelf_rule_id.layout_id", "in", self.ids), ("state", "not in", ("done", "cancel")),
            ], limit=1):
                raise ValidationError("Hoàn tất hoặc hủy phiếu bổ sung kệ đang chờ trước khi đổi vị trí.")
        return super().write(vals)


class ReceivingShelfRule(models.Model):
    _name = "gs25.receiving.shelf.rule"
    _description = "Định mức bổ sung lên kệ GS25"
    _rec_name = "product_id"
    _check_company_auto = True

    active = fields.Boolean(default=True, string="Hoạt động")
    layout_id = fields.Many2one("gs25.receiving.shelf.layout", required=True, ondelete="restrict",
                                index=True, string="Vị trí lưu trữ và kệ")
    company_id = fields.Many2one(related="layout_id.company_id", store=True, index=True)
    warehouse_id = fields.Many2one(related="layout_id.warehouse_id", store=True, string="Kho NVT")
    storage_id = fields.Many2one(related="layout_id.storage_id", string="Kho lưu trữ")
    shelf_id = fields.Many2one(related="layout_id.shelf_id", string="Kệ bán hàng")
    product_id = fields.Many2one("product.product", required=True, check_company=True, ondelete="restrict",
                                 string="Sản phẩm")
    product_categ_id = fields.Many2one(related="product_id.categ_id", store=True, string="Danh mục sản phẩm")
    uom_id = fields.Many2one("uom.uom", required=True, ondelete="restrict", string="Đơn vị định mức")
    minimum_qty = fields.Float(required=True, string="Tối thiểu trên kệ")
    target_qty = fields.Float(required=True, string="Mục tiêu trên kệ")
    on_shelf_qty = fields.Float(compute="_compute_shelf_need", string="Tồn trên kệ")
    inbound_qty = fields.Float(compute="_compute_shelf_need", search="_search_inbound_qty", string="Đang chuyển lên kệ")
    outbound_qty = fields.Float(compute="_compute_shelf_need", string="Cam kết rời kệ")
    effective_qty = fields.Float(compute="_compute_shelf_need", string="Tồn hiệu dụng")
    need_qty = fields.Float(compute="_compute_shelf_need", search="_search_need_qty", aggregator=None,
                            string="Nhu cầu bổ sung")
    available_qty = fields.Float(compute="_compute_shelf_need", string="Tồn lưu trữ đủ điều kiện")
    transfer_qty = fields.Float(compute="_compute_shelf_need", search="_search_transfer_qty", aggregator=None,
                                string="Có thể chuyển")
    remaining_qty = fields.Float(compute="_compute_shelf_need", search="_search_remaining_qty", string="Thiếu sau đề xuất")
    lot_preview = fields.Text(compute="_compute_shelf_need", string="Lô dự kiến và lý do loại")
    can_create_shelf = fields.Boolean(compute="_compute_shelf_need", string="Có thể lập phiếu")
    shelf_need_result = fields.Selection([
        ("none", "Không cần bổ sung"), ("full", "Có thể điều chuyển đủ"),
        ("partial", "Có thể điều chuyển một phần"), ("shortage", "Thiếu hàng lưu trữ"),
    ], compute="_compute_shelf_need", string="Kết luận bổ sung")

    _valid_qty = models.Constraint(
        "CHECK(minimum_qty >= 0 AND target_qty >= minimum_qty)", "Mục tiêu phải lớn hơn hoặc bằng mức tối thiểu không âm.",
    )
    _one_active_rule = models.UniqueIndex(
        "(layout_id, product_id) WHERE active", "Sản phẩm chỉ có một định mức đang hoạt động trên kệ.",
    )

    @api.onchange("product_id")
    def _onchange_product_shelf(self):
        self.uom_id = self.product_id.uom_id

    @api.constrains("layout_id", "product_id", "uom_id", "minimum_qty", "target_qty", "active")
    def _gs25_validate_shelf_rule(self):
        for rule in self:
            rule.layout_id.sudo()._gs25_check_layout()
            if not rule.product_id.is_storable or _base_unit(rule.product_id.uom_id) != _base_unit(rule.uom_id):
                raise ValidationError("Chọn sản phẩm lưu kho và đơn vị tính cùng nhóm quy đổi của sản phẩm.")
            _check_quantity(rule.minimum_qty, rule.uom_id)
            _check_quantity(rule.target_qty, rule.uom_id)
            if rule.uom_id.compare(rule.target_qty, rule.minimum_qty) < 0:
                raise ValidationError("Mục tiêu không được thấp hơn mức tối thiểu trên kệ.")
            if rule.product_id.tracking == "serial":
                for quantity in (rule.minimum_qty, rule.target_qty):
                    units = rule.uom_id._compute_quantity(quantity, rule.product_id.uom_id, round=False)
                    if rule.product_id.uom_id.compare(units, round(units)):
                        raise ValidationError("Định mức sản phẩm theo số sê-ri phải quy đổi ra số lượng nguyên.")

    @api.model_create_multi
    def create(self, vals_list):
        self.check_access("create")
        defaults = self.default_get(["layout_id"])
        layouts = self.env["gs25.receiving.shelf.layout"].browse([
            vals.get("layout_id", defaults.get("layout_id")) for vals in vals_list
            if vals.get("layout_id", defaults.get("layout_id"))
        ])
        layouts.check_access("read")
        layouts._gs25_lock()
        records = super().create(vals_list)
        records.layout_id._gs25_touch()
        return records

    def write(self, vals):
        self.check_access("write")
        layouts = self.layout_id | self.env["gs25.receiving.shelf.layout"].browse(vals.get("layout_id"))
        layouts.check_access("read")
        layouts._gs25_lock()
        if {"layout_id", "product_id", "uom_id", "active"} & vals.keys() and self.env["stock.picking"].sudo().search_count([
            ("gs25_shelf_rule_id", "in", self.ids), ("state", "not in", ("done", "cancel")),
        ], limit=1):
            raise ValidationError("Hoàn tất hoặc hủy phiếu đang chờ trước khi đổi sản phẩm, vị trí hoặc đơn vị tính.")
        result = super().write(vals)
        layouts._gs25_touch()
        return result

    def _gs25_check_actor(self):
        self.ensure_one()
        if not self.env.user.has_group(ROLE + "user"):
            raise AccessError("Chỉ nhân viên tiếp nhận NVT được thực hiện nghiệp vụ kệ.")
        self.check_access("read")
        if self.company_id not in self.env.companies:
            raise AccessError("Định mức ngoài công ty được phép.")

    def _gs25_shelf_lock(self, allow_inactive=False):
        self._gs25_check_actor()
        technical = self.sudo().with_context({}, allowed_company_ids=[self.company_id.id])
        technical.layout_id._gs25_lock()
        technical.invalidate_recordset()
        self._gs25_check_actor()
        if not allow_inactive:
            if not technical.active or not technical.layout_id.active:
                raise ValidationError("Định mức hoặc cấu hình kệ đã ngừng hoạt động.")
            _lock_locations(technical.storage_id | technical.shelf_id | technical.warehouse_id.lot_stock_id)
            technical.layout_id._gs25_check_layout()
        return technical

    def _gs25_quants(self, location):
        return self.env["stock.quant"].search([
            ("company_id", "=", self.company_id.id), ("product_id", "=", self.product_id.id),
            ("location_id", "=", location.id), ("owner_id", "=", False),
        ], order=self.env["stock.quant"]._get_removal_strategy_order("fefo"))

    def _gs25_shelf_commitments(self, exclude=None):
        self.ensure_one()
        shelf = self.shelf_id
        Move = self.env["stock.move"]
        domain = [
            ("company_id", "=", self.company_id.id), ("product_id", "=", self.product_id.id),
            ("state", "in", PENDING_MOVES),
        ]
        if exclude:
            domain.append(("picking_id", "!=", exclude.id))
        incoming = Move.search(domain + [
            ("location_dest_id", "=", shelf.id), ("location_id", "!=", shelf.id),
            ("location_id", "child_of", self.warehouse_id.lot_stock_id.id),
        ])
        outgoing = Move.search(domain + [("location_id", "=", shelf.id), ("location_dest_id", "!=", shelf.id)])
        # A sale from the stock root can reserve a specific shelf. A direct shelf
        # move already counts demand, so its reserved lines must not be added again.
        indirect = self.env["stock.move.line"].search([
            ("company_id", "=", self.company_id.id), ("product_id", "=", self.product_id.id),
            ("location_id", "=", shelf.id), ("location_dest_id", "!=", shelf.id),
            ("move_id.state", "in", PENDING_MOVES), ("move_id.location_id", "!=", shelf.id),
            ("owner_id", "=", False),
        ])
        incoming = incoming.filtered(lambda m: m.location_id != self.storage_id or m.picking_id.gs25_shelf_rule_id)
        return sum(incoming.mapped("product_qty")), sum(outgoing.mapped("product_qty")) + sum(
            indirect.mapped("quantity_product_uom")
        )

    def _gs25_eligible_shelf_stock(self, lock_lots=False):
        self.ensure_one()
        product = self.product_id
        quants = self._gs25_quants(self.storage_id)
        lots = quants.lot_id
        held = _held_lots(self.storage_id, product, lots, lock_cases=lock_lots)
        if lock_lots:
            _lock_lots(lots)
        now = fields.Datetime.now()
        day = fields.Date.context_today(self, timestamp=now)
        minimum = product._gs25_receiving_minimum_days(self.company_id)
        eligible, reasons = [], set()
        available_by_lot = defaultdict(float)
        for quant in quants.filtered(lambda q: not q.package_id):
            available_by_lot[quant.lot_id.id or False] += quant.quantity - quant.reserved_quantity
        seen = set()
        for quant in quants:
            lot = quant.lot_id
            lot_key = lot.id or False
            expiry = lot.expiration_date
            row_free = quant.quantity - quant.reserved_quantity
            free = product.uom_id.round(available_by_lot[lot_key], rounding_method="DOWN")
            status = False
            if quant.package_id:
                status = "Hàng đóng kiện"
            elif lot_key in seen:
                continue
            elif product.uom_id.compare(free, 0) <= 0:
                status = "Hết tồn khả dụng hoặc đã giữ chỗ"
            elif product.uom_id.compare(row_free, 0) <= 0:
                # Preserve the native FIFO ordering of the first usable quant within the lot.
                continue
            elif (product.id, lot_key) in held:
                status = "Đang chờ loại bỏ"
            elif product.tracking != "none" and not lot:
                status = "Thiếu lô"
            elif expiry and expiry <= now:
                status = "Hết hạn"
            elif (product.use_expiration_date or minimum) and (
                not expiry or (fields.Date.context_today(self, timestamp=expiry) - day).days < minimum
            ):
                status = "Thiếu HSD hoặc dưới ngưỡng cấu hình"
            if status:
                reasons.add((lot.name or "Không quản lý lô", status))
            else:
                eligible.append((quant, min(free, 1.0) if product.tracking == "serial" else free))
            if not quant.package_id:
                seen.add(lot_key)
        return eligible, sorted(reasons)

    def _gs25_shelf_snapshot(self, exclude=None, lock_lots=False):
        self.ensure_one()
        base = self.product_id.uom_id
        unit = self.uom_id
        threshold = unit._compute_quantity(self.minimum_qty, base, round=False)
        target = unit._compute_quantity(self.target_qty, base, round=False)
        on_shelf = sum(self._gs25_quants(self.shelf_id).mapped("quantity"))
        inbound, outbound = self._gs25_shelf_commitments(exclude)
        effective = base.round(on_shelf + inbound - outbound)
        need = base.round(target - effective) if base.compare(effective, threshold) < 0 else 0.0
        eligible, reasons = self._gs25_eligible_shelf_stock(lock_lots)
        available = sum(quantity for _quant, quantity in eligible)
        by_rule_uom = base._compute_quantity(min(need, available), unit, round=False)
        transfer = unit._compute_quantity(unit.round(by_rule_uom, rounding_method="DOWN"), base, round=False)
        plan = defaultdict(float)
        remaining = transfer
        for quant, free in eligible:
            if base.compare(remaining, 0) <= 0:
                break
            taken = min(remaining, free)
            plan[quant.lot_id.id or False] += taken
            remaining -= taken
        return {
            "on_shelf": on_shelf, "inbound": inbound, "outbound": outbound, "effective": effective,
            "need": need, "available": available, "transfer": transfer, "plan": dict(plan), "reasons": reasons,
            "remaining": max(0.0, base.round(target - effective - transfer)) if need or inbound else 0.0,
        }

    @api.depends("layout_id.active", "layout_id.storage_id", "layout_id.shelf_id", "layout_id.write_date",
                 "product_id", "uom_id", "minimum_qty", "target_qty", "active")
    @api.depends_context("uid")
    def _compute_shelf_need(self):
        for rule in self:
            can_read = rule.layout_id.active and rule.active and rule.company_id in self.env.companies and rule.product_id
            preview = rule.sudo().with_context({}, allowed_company_ids=[rule.company_id.id])._gs25_shelf_snapshot() \
                if can_read else {}
            unit, base = rule.uom_id, rule.product_id.uom_id

            def display(key):
                value = preview.get(key, 0.0)
                return base._compute_quantity(value, unit, round=False) if value else 0.0

            rule.on_shelf_qty, rule.inbound_qty, rule.outbound_qty = (display(key) for key in ("on_shelf", "inbound", "outbound"))
            rule.effective_qty, rule.need_qty = display("effective"), display("need")
            rule.available_qty, rule.transfer_qty = display("available"), display("transfer")
            rule.remaining_qty = display("remaining")
            if not rule.need_qty:
                rule.shelf_need_result = "none"
            elif not rule.transfer_qty:
                rule.shelf_need_result = "shortage"
            else:
                rule.shelf_need_result = "partial" if unit.compare(rule.transfer_qty, rule.need_qty) < 0 else "full"
            lots = self.env["stock.lot"].sudo()
            text = ["%s · %g %s" % (
                lots.browse(lot_id).name if lot_id else "Không quản lý lô",
                base._compute_quantity(qty, unit, round=False), unit.name,
            ) for lot_id, qty in preview.get("plan", {}).items()]
            text.extend("%s · %s" % reason for reason in preview.get("reasons", []))
            if not rule.need_qty:
                text.insert(0, "Tồn hiệu dụng đã đạt mức tối thiểu. Không cần chọn lô điều chuyển."
                            if can_read else "Định mức hoặc cấu hình vị trí kệ chưa hoạt động.")
            rule.lot_preview = "\n".join(text)
            rule.can_create_shelf = bool(rule.transfer_qty and self.env.user.has_group(ROLE + "user"))

    def _gs25_search_shelf_quantity(self, field, operator, value):
        if operator not in ("=", "!=", "<", "<=", ">", ">=", "in", "not in"):
            return NotImplemented
        # Evaluate the same on-demand quantities as the list, within the user's record rules.
        candidates = self.with_context(active_test=False).search([])
        matching = candidates.filtered_domain([(field, operator, value)])
        return [("id", "in", matching.ids)]

    def _search_inbound_qty(self, operator, value):
        return self._gs25_search_shelf_quantity("inbound_qty", operator, value)

    def _search_need_qty(self, operator, value):
        return self._gs25_search_shelf_quantity("need_qty", operator, value)

    def _search_transfer_qty(self, operator, value):
        return self._gs25_search_shelf_quantity("transfer_qty", operator, value)

    def _search_remaining_qty(self, operator, value):
        return self._gs25_search_shelf_quantity("remaining_qty", operator, value)

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        result = super().fields_get(allfields, attributes)
        if not attributes or "sortable" in attributes:
            for name in SHELF_SORT_FIELDS & result.keys():
                result[name]["sortable"] = True
        return result

    @api.model
    def _search(self, domain, offset=0, limit=None, order=None, *, active_test=True, bypass_access=False):
        terms = [part.split()[0] for part in (order or "").split(",") if part.strip()]
        if not SHELF_SORT_FIELDS.intersection(terms):
            return super()._search(domain, offset, limit, order, active_test=active_test, bypass_access=bypass_access)

        self._check_qorder(order)
        query = super()._search(domain, active_test=active_test, bypass_access=bypass_access)
        # Sort the complete filtered set before taking a page, without storing stock quantities.
        rules = self.browse(query.get_result_ids()).sorted(order + ", id")
        offset = offset or 0
        stop = offset + limit if limit else None
        return rules[offset:stop]._as_query()

    @api.model
    def _gs25_shelf_rule_action(self, ids=None):
        action = self.env["ir.actions.actions"]._for_xml_id("gs25_receiving.action_shelf_need")
        if ids is not None:
            action["domain"] = [("id", "in", ids)]
        return action
