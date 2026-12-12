from odoo import models


class StockWarehouse(models.Model):
    _inherit = "stock.warehouse"

    def _gs25_excluded_stock_locations(self):
        locations = super()._gs25_excluded_stock_locations().sudo()
        company = [("company_id", "=", self.company_id.id)]
        configs = self.env["gs25.receiving.quarantine.config"].sudo().with_context(active_test=False).search(company)
        policies = self.env["gs25.receiving.resolution.policy"].sudo().with_context(active_test=False).search(company)
        used = self.env["stock.picking"].sudo().search(company + [
            ("state", "=", "done"), "|", ("gs25_inventory_destination", "=", "quarantine"),
            ("gs25_resolution_kind", "=", "return"),
        ])
        return locations | configs.root_id | policies.dw_return_location_id | used.location_dest_id

    def _gs25_supply_minimum_days(self, product):
        return product._gs25_receiving_minimum_days(self.company_id)

    def _gs25_eligible_inbound_qty(self, move, budgets):
        quantity = super()._gs25_eligible_inbound_qty(move, budgets)
        if move.picking_id.gs25_inventory_destination == "store":
            # RC-3 creates this move from the accepted QC quantities.
            return quantity
        origins = move if move.picking_id.gs25_receipt_scope else move.move_orig_ids
        visited = self.env["stock.move"]
        receipts = self.env["stock.move"]
        while origins:
            visited |= origins
            receipt_moves = origins.filtered(lambda origin: origin.picking_id.gs25_receipt_scope)
            receipts |= receipt_moves
            origins = (origins - receipt_moves).move_orig_ids - visited

        known = []
        for receipt_move in receipts:
            receipt = receipt_move.picking_id
            product = move.product_id
            known.append(receipt_move.id)
            if receipt_move.id in budgets:
                continue
            if receipt_move.state == "cancel":
                limit = 0.0
            elif receipt.gs25_quality_state == "confirmed":
                quality = receipt._gs25_current_quality().filtered(
                    lambda line: line.count_line_id.receipt_move_id == receipt_move
                    and line.count_line_id.expected_product_id == product and line.product_id == product
                )
                limit = sum(
                    min(line.uom_id._compute_quantity(line.accepted_qty, product.uom_id, round=False),
                        line.count_line_id.expected_uom_id._compute_quantity(
                            line.count_line_id.shipped_qty, product.uom_id, round=False))
                    for line in quality
                )
            elif receipt.gs25_count_state == "confirmed":
                counts = receipt._gs25_current_count().filtered(
                    lambda line: line.receipt_move_id == receipt_move and line.expected_product_id == product
                    and line.actual_product_id == product and line.is_counted
                )
                limit = sum(
                    min(line.uom_id._compute_quantity(line.counted_qty, product.uom_id, round=False),
                        line.expected_uom_id._compute_quantity(line.shipped_qty, product.uom_id, round=False))
                    for line in counts
                )
            else:
                limit = receipt_move.product_qty
            budgets[receipt_move.id] = limit
        if not known:
            return quantity
        remaining = quantity
        for receipt_id in known:
            allocated = min(remaining, budgets[receipt_id])
            budgets[receipt_id] -= allocated
            remaining -= allocated
        return quantity - remaining
