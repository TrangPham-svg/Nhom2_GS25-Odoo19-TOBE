from collections import defaultdict
from datetime import datetime

from odoo import fields, models
from odoo.exceptions import ValidationError

from .shelf_replenishment import _held_lots, _lock_locations, _lock_lots


class GS25PosSaleImport(models.Model):
    _inherit = "gs25.pos.sale.import"

    def _gs25_sale_stock_plan(self, warehouse, quantity_by_product):
        layout = self.env["gs25.receiving.shelf.layout"]._gs25_for_warehouse(warehouse)
        if not layout:
            return super()._gs25_sale_stock_plan(warehouse, quantity_by_product)

        layout._gs25_lock()
        if not layout.active:
            return super()._gs25_sale_stock_plan(warehouse, quantity_by_product)

        shelf = layout.shelf_id
        _lock_locations(layout.storage_id | shelf | warehouse.lot_stock_id)
        layout._gs25_check_layout()

        Product = self.env["product.product"]
        products = Product.browse(sorted(p.id for p in quantity_by_product))
        quants = self._gs25_lock_pos_shelf_stock(shelf, products)
        available = self._gs25_pos_shelf_availability(quants)
        plan, shortages = {}, []
        for product in products:
            unit = product.uom_id
            demand = quantity_by_product[product]
            if product.tracking == "serial" and unit.compare(demand, round(demand)):
                raise ValidationError("Số lượng bán của %s theo số sê-ri phải là số nguyên." % product.display_name)
            remaining = demand
            lines = []
            for lot_id, quantity in available[product.id]:
                take = min(remaining, quantity)
                lines.append((lot_id, take))
                remaining = unit.round(remaining - take)
                if unit.is_zero(remaining):
                    break
            if unit.compare(remaining, 0) > 0:
                shortages.append("- %s: cần %g, khả dụng %g, thiếu %g %s" % (
                    product.display_name, demand, unit.round(demand - remaining), remaining, unit.name,
                ))
            plan[product.id] = lines

        if shortages:
            raise ValidationError(
                "Không đủ tồn khả dụng tại kệ bán hàng %s sau khi loại trừ hàng hết hạn, "
                "cách ly, đã giữ chỗ hoặc đang bị chặn:\n%s\n\n"
                "Hãy vào Nghiệp vụ → Nhu cầu bổ sung lên kệ để bổ sung hàng, "
                "sau đó cập nhật tồn lại trên cùng phiếu POS này."
                % (shelf.complete_name, "\n".join(shortages))
            )
        return shelf.with_env(self.env), plan

    def _gs25_lock_pos_shelf_stock(self, shelf, products):
        Quant = self.env["stock.quant"]
        quants = Quant.search([
            ("company_id", "=", self.company_id.id), ("location_id", "=", shelf.id),
            ("product_id", "in", products.ids), ("owner_id", "=", False), ("package_id", "=", False),
        ], order=Quant._get_removal_strategy_order("fefo"))
        # Use the order of the Date Check and shelf flows: decisions, lots, then quants.
        lots = quants.lot_id.sudo()
        held = _held_lots(shelf, products, lots, lock_cases=True)
        _lock_lots(lots)
        if quants:
            quants.flush_recordset(["quantity", "reserved_quantity"])
            self.env.cr.execute(
                "SELECT id FROM stock_quant WHERE id IN %s ORDER BY id FOR UPDATE", (tuple(quants.ids),),
            )
            quants.invalidate_recordset(["quantity", "reserved_quantity", "removal_date"])
            quants = quants.sorted(lambda q: (q.removal_date or datetime.max, q.in_date or datetime.max, q.id))
        return quants.filtered(lambda q: (q.product_id.id, q.lot_id.id or False) not in held)

    def _gs25_pos_shelf_availability(self, quants):
        now = fields.Datetime.now()
        totals = defaultdict(float)
        eligible = quants.filtered(lambda q: (
            (q.product_id.tracking == "none" or q.lot_id)
            and (not q.lot_id.expiration_date or q.lot_id.expiration_date > now)
            and (not q.product_id.use_expiration_date or q.lot_id.expiration_date)
        ))
        for quant in eligible:
            totals[quant.product_id.id, quant.lot_id.id or False] += quant.quantity - quant.reserved_quantity
        available = defaultdict(list)
        for quant in eligible:
            product = quant.product_id
            if product.uom_id.compare(quant.quantity, quant.reserved_quantity) <= 0:
                continue
            lot_id = quant.lot_id.id or False
            quantity = product.uom_id.round(totals.pop((product.id, lot_id), 0), rounding_method="DOWN")
            if product.tracking == "serial":
                quantity = 1.0 if quantity >= 1.0 else 0.0
            if product.uom_id.compare(quantity, 0) > 0:
                available[product.id].append((lot_id, quantity))
        return available

    def _gs25_reserve_sale_picking(self, picking, plan):
        if plan is None:
            return super()._gs25_reserve_sale_picking(picking, plan)

        # Reserve the complete, locked plan on exact lots before confirm can assign a move.
        self.env["stock.move.line"].create([{
            "move_id": move.id, "picking_id": picking.id, "company_id": move.company_id.id,
            "product_id": move.product_id.id, "product_uom_id": move.product_uom.id,
            "location_id": picking.location_id.id, "location_dest_id": picking.location_dest_id.id,
            "quantity": quantity, "lot_id": lot_id, "package_id": False, "owner_id": False, "picked": False,
        } for move in picking.move_ids for lot_id, quantity in plan[move.product_id.id]])
        picking.action_confirm()
        picking.move_ids._recompute_state()
        for move in picking.move_ids:
            actual = defaultdict(float)
            for line in move.move_line_ids:
                if line.location_id != picking.location_id or line.package_id or line.owner_id:
                    raise ValidationError("Phiếu xuất POS chỉ được lấy hàng khả dụng tại vị trí kệ bán hàng.")
                actual[line.lot_id.id or False] += line.quantity_product_uom
            planned = dict(plan[move.product_id.id])
            if actual.keys() != planned.keys() or any(
                move.product_uom.compare(quantity, actual[lot_id]) for lot_id, quantity in planned.items()
            ):
                raise ValidationError("Phân bổ lô tại kệ bán hàng đã thay đổi. Hãy cập nhật tồn lại trên cùng phiếu POS.")
