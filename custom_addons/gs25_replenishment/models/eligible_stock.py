from collections import defaultdict
from datetime import datetime

from odoo import fields, models
from odoo.exceptions import ValidationError


PENDING_MOVES = ("waiting", "confirmed", "partially_available", "assigned")


class StockWarehouse(models.Model):
    _inherit = "stock.warehouse"

    def _gs25_excluded_stock_locations(self):
        self.ensure_one()
        return self.env["stock.location"]

    def _gs25_supply_minimum_days(self, product):
        return 0

    def _gs25_eligible_stock_locations(self):
        self.ensure_one()
        Location = self.env["stock.location"].sudo().with_context(active_test=False)
        locations = Location.search([
            ("id", "child_of", self.lot_stock_id.id),
            ("company_id", "=", self.company_id.id), ("usage", "=", "internal"),
        ])
        blocked = set(self._gs25_excluded_stock_locations().ids) | set(locations.filtered(lambda loc: not loc.active).ids)
        eligible = locations.filtered(lambda loc: not blocked.intersection(
            int(node) for node in loc.parent_path.split("/") if node
        ))
        return locations, eligible

    def _gs25_stock_lot_reason(self, product, lot, now, minimum=0):
        if product.tracking != "none" and not lot:
            return "Thiếu lô"
        expiry = lot.expiration_date
        if expiry and expiry <= now:
            return "Hết hạn"
        if (product.use_expiration_date or minimum) and (
            not expiry
            or (fields.Date.context_today(self, timestamp=expiry) - fields.Date.context_today(self, timestamp=now)).days < minimum
        ):
            return "Thiếu HSD hoặc dưới ngưỡng cấu hình"
        return False

    def _gs25_stock_holds(self, products, lots, locations, lock=False):
        self.ensure_one()
        # A draft Scrap blocks its exact stock bucket. Date Check decisions have
        # a lot and a quantity, with no source location until execution.
        scraps = self.env["stock.scrap"].sudo().search([
            ("company_id", "=", self.company_id.id), ("location_id", "in", locations.ids),
            ("product_id", "in", products.ids), ("state", "=", "draft"),
        ])
        if lock:
            self._gs25_lock_stock_rows(scraps)
            scraps = scraps.filtered(lambda scrap: scrap.state == "draft")
        draft = {(rec.location_id.id, rec.product_id.id, rec.lot_id.id or False) for rec in scraps}
        quantities = defaultdict(float)
        if self.gs25_store_scope and lots and "gs25.date.check.record" in self.env:
            Case = self.env["gs25.date.check.record"].sudo()
            supports_positions = hasattr(Case, "_gs25_position_commitments")
            scope = [("state", "in", ("draft", "waiting", "approved"))]
            if supports_positions:
                scope = ["|", ("quarantine_reported_at", "!=", False), *scope]
            cases = Case.search([("company_id", "=", self.company_id.id), ("lot_id", "in", lots.ids), *scope])
            if lock:
                self._gs25_lock_stock_rows(cases)
            if supports_positions:
                quantities.update(cases._gs25_position_commitments())
                cases = cases.filtered(lambda case: not case.inspection_required)
            for case in cases.filtered(lambda rec: rec.state == "approved" and rec.proposed_action == "remove"):
                quantities[case.lot_id.id] += max(0, case.checked_quantity)
        return draft, quantities

    def _gs25_lock_stock_rows(self, records, exclusive=False):
        if records:
            records.flush_recordset()
            self.env.cr.execute(
                'SELECT id FROM "%s" WHERE id IN %%s ORDER BY id FOR %s' %
                (records._table, "UPDATE" if exclusive else "SHARE"),
                (tuple(records.ids),),
            )
            records.invalidate_recordset()

    def _gs25_qualified_stock(self, products, *, locations=None, supply=False, lock=False, own_reservation=None):
        """Return warehouse quantities in each product's inventory UoM."""
        self.ensure_one()
        physical_locations, eligible_locations = self._gs25_eligible_stock_locations()
        Quant = self.env["stock.quant"].sudo()
        quants = Quant.search([
            ("company_id", "=", self.company_id.id), ("location_id", "in", physical_locations.ids),
            ("product_id", "in", products.ids), ("owner_id", "=", False),
        ])
        if lock:
            self._gs25_lock_stock_rows(physical_locations)
        draft, holds = self._gs25_stock_holds(products, quants.lot_id, physical_locations, lock)
        if lock:
            self._gs25_lock_stock_rows(quants.lot_id)
            self._gs25_lock_stock_rows(quants, exclusive=True)
        eligible_ids = set(eligible_locations.ids)
        physical_ids = set(physical_locations.ids)
        scope_ids = set((physical_locations if locations is None else locations).ids)
        result = {
            product.id: dict(physical=0.0, eligible=0.0, available=0.0, rows=[], reasons=set(),
                             eligible_locations=eligible_ids, physical_locations=physical_ids)
            for product in products
        }

        now = fields.Datetime.now()
        own_reservation = dict(own_reservation or {})
        minimum = {p.id: self._gs25_supply_minimum_days(p) for p in products} if supply else {}
        # Allocate a warehouse-wide hold once, in stable location order. Draft
        # Scrap or another whole-bucket exclusion can satisfy the same lot hold.
        prepared = []
        for quant in quants.sorted(lambda q: (q.location_id.id, q.id)):
            product, lot = quant.product_id, quant.lot_id
            key = (quant.location_id.id, product.id, lot.id or False)
            if quant.location_id.id not in eligible_ids:
                reason = "Vị trí không đủ điều kiện"
            elif quant.package_id:
                reason = "Hàng đóng kiện"
            elif key in draft:
                reason = "Đang chờ loại bỏ"
            else:
                reason = self._gs25_stock_lot_reason(product, lot, now)
            if reason and quant.location_id.id in eligible_ids and not quant.package_id:
                holds[lot.id] = max(0.0, holds[lot.id] - max(0.0, quant.quantity))
                key = (quant.location_id.id, lot.id)
                holds[key] = max(0.0, holds[key] - max(0.0, quant.quantity))
            prepared.append((quant, reason))

        for quant, reason in prepared:
            product, lot = quant.product_id, quant.lot_id
            quantity = quant.quantity
            if reason:
                qualified = 0.0
            else:
                key = (quant.location_id.id, lot.id)
                exact_hold = min(max(0.0, quantity), holds[key])
                holds[key] -= exact_hold
                legacy_hold = min(max(0.0, quantity - exact_hold), holds[lot.id])
                holds[lot.id] -= legacy_hold
                held = exact_hold + legacy_hold
                qualified = quantity - held
                if held:
                    reason = "Đang chờ loại bỏ"
                if minimum.get(product.id):
                    threshold_reason = self._gs25_stock_lot_reason(product, lot, now, minimum[product.id])
                    if threshold_reason:
                        qualified, reason = 0.0, threshold_reason
            if quant.location_id.id not in scope_ids:
                continue
            row = result[product.id]
            if reason:
                row["reasons"].add((lot.name or "Không quản lý lô", reason))
            row["physical"] += quantity
            row["eligible"] += qualified
            key = (quant.location_id.id, product.id, lot.id or False)
            credit = min(own_reservation.get(key, 0.0), max(0.0, quant.reserved_quantity))
            own_reservation[key] = own_reservation.get(key, 0.0) - credit
            free = qualified - quant.reserved_quantity + credit
            row["available"] += free if qualified else 0.0
            if qualified or free > 0:
                row["rows"].append((quant, qualified, free))

        for row in result.values():
            row["available"] = max(0.0, row["available"])
            row["rows"].sort(key=lambda item: (
                item[0].removal_date or datetime.max, item[0].in_date or datetime.max, item[0].id,
            ))
        return result

    def _gs25_qualified_allocations(self, products, stock):
        """FEFO, net negative quants within the same location and lot."""
        available = {}
        for p in products:
            buckets = defaultdict(float)
            rows = stock[p.id]["rows"]
            for quant, _qualified, free in rows:
                buckets[quant.location_id.id, quant.lot_id.id or False] += free
            available[p.id] = []
            for quant, _qualified, free in rows:
                if p.uom_id.compare(free, 0) <= 0:
                    continue
                key = quant.location_id.id, quant.lot_id.id or False
                quantity = p.uom_id.round(buckets.pop(key, 0.0), rounding_method="DOWN")
                if p.uom_id.compare(quantity, 0) > 0:
                    available[p.id].append((quant, min(quantity, 1.0) if p.tracking == "serial" else quantity))
        return available

    def _gs25_take_qualified_stock(self, product, available, quantity):
        demand = quantity
        plan = []
        while available and product.uom_id.compare(quantity, 0) > 0:
            quant, free = available[0]
            taken = min(quantity, free)
            plan.append((quant.location_id.id, quant.lot_id.id or False, taken))
            quantity = product.uom_id.round(quantity - taken)
            if product.uom_id.compare(free, taken) == 0:
                available.pop(0)
            else:
                available[0] = (quant, free - taken)
        return plan, demand - quantity

    def _gs25_reserve_qualified_move(self, move, plan):
        self.env["stock.move.line"].with_env(move.env).create([{
            "move_id": move.id, "picking_id": move.picking_id.id, "company_id": move.company_id.id,
            "product_id": move.product_id.id, "product_uom_id": move.product_id.uom_id.id,
            "location_id": location_id, "location_dest_id": move.location_dest_id.id,
            "quantity": quantity, "lot_id": lot_id,
        } for location_id, lot_id, quantity in plan])
        move._recompute_state()

    def _gs25_check_qualified_move_plan(self, move, plan):
        expected = defaultdict(float)
        actual = defaultdict(float)
        for location_id, lot_id, quantity in plan:
            expected[location_id, lot_id] += quantity
        for line in move.move_line_ids:
            if line.product_id != move.product_id or line.owner_id or line.package_id:
                raise ValidationError("Phân bổ hàng khác với nguồn đủ điều kiện đã kiểm tra.")
            actual[line.location_id.id, line.lot_id.id or False] += line.quantity_product_uom
        unit = move.product_id.uom_id
        if (expected.keys() != actual.keys()
                or any(unit.compare(quantity, actual[key]) for key, quantity in expected.items())
                or unit.compare(sum(actual.values()), move.product_qty)):
            raise ValidationError("Tồn đủ điều kiện đã thay đổi. Vui lòng kiểm tra lại nguồn hàng.")

    def _gs25_eligible_inbound_qty(self, move, budgets):
        """Count the boundary move once. Known lots contribute only when usable."""
        product = move.product_id
        demand = move.product_qty
        lines = move.move_line_ids
        origins = move.move_orig_ids.filtered(
            lambda origin: origin.product_id == product and origin.location_dest_id == move.location_id
        )
        if origins:
            done = origins.filtered(lambda origin: origin.state == "done")
            pending = origins.filtered(lambda origin: origin.state in PENDING_MOVES)
            demand = min(demand, sum(done.move_line_ids.mapped("quantity_product_uom")) + sum(pending.mapped("product_qty")))
            if not lines:
                lines = done.move_line_ids
        if not lines:
            return demand
        now = fields.Datetime.now()
        invalid = sum(ml.quantity_product_uom for ml in lines if ml.lot_id and
                      self._gs25_stock_lot_reason(product, ml.lot_id, now))
        return max(0.0, demand - invalid)

    def _gs25_eligible_outbound_qty(self, move, reserved, locations):
        """Subtract the unallocated demand and its eligible exact reservations once."""
        exact = 0.0
        counted = 0.0
        for ml in move.move_line_ids:
            quantity = ml.quantity_product_uom
            exact += quantity
            if ml.location_id.id not in locations or ml.owner_id:
                continue
            key = (ml.location_id.id, ml.product_id.id, ml.lot_id.id or False)
            eligible = min(quantity, reserved[key])
            reserved[key] -= eligible
            counted += eligible
        return counted + max(0.0, move.product_qty - exact)

    def _gs25_pending_store_receipts(self, products, locations):
        """The native push rule may create NVT/STOR only after NVT/IN is done."""
        if not self.gs25_store_scope or self.wh_input_stock_loc_id.id in locations:
            return self.env["stock.move"]
        return self.env["stock.move"].sudo().search([
            ("company_id", "=", self.company_id.id), ("product_id", "in", products.ids),
            ("state", "in", PENDING_MOVES), ("picking_type_id", "=", self.in_type_id.id),
            ("location_id.usage", "=", "transit"), ("location_dest_id", "=", self.wh_input_stock_loc_id.id),
            ("gs25_proposal_id.state", "=", "ordered"),
        ])

    def _gs25_forecast_boundaries(self, products, stock):
        locations = stock[products[0].id]["eligible_locations"]
        physical_locations = stock[products[0].id]["physical_locations"]
        moves = self.env["stock.move"].sudo().search([
            ("company_id", "=", self.company_id.id), ("product_id", "in", products.ids),
            ("state", "in", PENDING_MOVES), "|", ("location_id", "in", list(locations)),
            ("location_dest_id", "in", list(locations)),
        ], order="id")
        blocked_sources = physical_locations - locations
        excluded_roots = set(self._gs25_excluded_stock_locations().ids)
        inbound_ids, outbound_ids = [], []
        for move in moves:
            source = move.location_id.id in locations
            destination = move.location_dest_id.id in locations
            if (destination and not source and move.location_id.id not in blocked_sources
                    and not excluded_roots.intersection(
                        int(node) for node in (move.location_id.parent_path or "").split("/") if node
                    )):
                inbound_ids.append(move.id)
            elif source and not destination:
                outbound_ids.append(move.id)
        inbound = moves.browse(inbound_ids)
        upstream = inbound.move_orig_ids
        covered = upstream
        while upstream:
            upstream = upstream.move_orig_ids - covered
            covered |= upstream
        staged = self._gs25_pending_store_receipts(products, locations) - covered
        return inbound | staged, moves.browse(outbound_ids), locations

    def _gs25_forecast_reservations(self, stock):
        reserved = defaultdict(float)
        for row in stock.values():
            for quant, eligible, _free in row["rows"]:
                key = (quant.location_id.id, quant.product_id.id, quant.lot_id.id or False)
                reserved[key] += max(0.0, min(eligible, quant.reserved_quantity))
        return reserved

    def _gs25_qualified_forecast(self, products, *, lock=False):
        stock = self._gs25_qualified_stock(products, lock=lock)
        if not products:
            return stock
        inbound, outbound, locations = self._gs25_forecast_boundaries(products, stock)
        reserved = self._gs25_forecast_reservations(stock)
        for row in stock.values():
            row.update(incoming=0.0, outgoing=0.0)
        inbound_budgets = {}
        for move in inbound:
            stock[move.product_id.id]["incoming"] += self._gs25_eligible_inbound_qty(move, inbound_budgets)
        for move in outbound:
            stock[move.product_id.id]["outgoing"] += self._gs25_eligible_outbound_qty(move, reserved, locations)
        for row in stock.values():
            row["forecast"] = row["eligible"] + row["incoming"] - row["outgoing"]
        return stock

    def _gs25_adaptive_forecast(self, products, stock, now, horizons):
        if not products:
            return {}
        inbound, outbound, locations = self._gs25_forecast_boundaries(products, stock)
        reserved = self._gs25_forecast_reservations({p.id: stock[p.id] for p in products})
        events = {p.id: defaultdict(float) for p in products}
        tails = {p.id: defaultdict(float) for p in products}
        result = {p.id: dict(eligible=stock[p.id]["eligible"], incoming=0.0, outgoing=0.0,
                            late_incoming=0.0, overdue_incoming=0.0, unknown_incoming=0.0)
                  for p in products}
        budgets = {}
        for move in inbound.sorted(lambda m: (not m.date or m.date < now, m.date or datetime.max, m.id)):
            product_id = move.product_id.id
            row = result[product_id]
            quantity = self._gs25_eligible_inbound_qty(move, budgets)
            if not move.date:
                row["unknown_incoming"] += quantity
            elif move.date < now:
                row["overdue_incoming"] += quantity
            elif move.date > horizons[product_id]:
                row["late_incoming"] += quantity
                tails[product_id][move.date] += quantity
            else:
                row["incoming"] += quantity
                events[product_id][move.date] += quantity
        for move in outbound.sorted(lambda m: (m.date or now, m.id)):
            product_id = move.product_id.id
            date = max(now, move.date or now)
            quantity = self._gs25_eligible_outbound_qty(move, reserved, locations)
            if date > horizons[product_id]:
                tails[product_id][date] -= quantity
            else:
                result[product_id]["outgoing"] += quantity
                events[product_id][date] -= quantity
        for product_id, row in result.items():
            projected = row["eligible"]
            minimum = projected
            for date in sorted(events[product_id]):
                projected += events[product_id][date]
                minimum = min(minimum, projected)
            row["forecast"] = row["eligible"] + row["incoming"] - row["outgoing"]
            row["minimum_projected"] = minimum
            projected = peak = row["forecast"]
            for date in sorted(tails[product_id]):
                projected += tails[product_id][date]
                peak = max(peak, projected)
            row["late_peak"] = peak
        return result
