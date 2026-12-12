from odoo import models

from .shelf_replenishment import _lock_locations


class GS25PosSaleImport(models.Model):
    _inherit = "gs25.pos.sale.import"

    def _gs25_sale_stock_plan(self, warehouse, quantity_by_product):
        layout = self.env["gs25.receiving.shelf.layout"]._gs25_for_warehouse(warehouse)
        if layout:
            layout._gs25_lock()
            if layout.active:
                _lock_locations(layout.storage_id | layout.shelf_id | warehouse.lot_stock_id)
                layout._gs25_check_layout()
                return super()._gs25_sale_stock_plan(warehouse, quantity_by_product, shelf=layout.shelf_id)
        return super()._gs25_sale_stock_plan(warehouse, quantity_by_product)
