def migrate(cr, version):
    # Populate the parent before Odoo initializes the stored related field on sale lines.
    cr.execute("ALTER TABLE gs25_pos_sale_import ADD COLUMN IF NOT EXISTS purpose varchar")
    cr.execute("""
        UPDATE gs25_pos_sale_import AS batch
           SET purpose = 'stock'
          FROM stock_picking AS picking
          JOIN stock_picking_type AS picking_type ON picking_type.id = picking.picking_type_id
         WHERE batch.purpose IS NULL
           AND batch.state = 'done'
           AND picking.id = batch.picking_id
           AND picking.state = 'done'
           AND picking.company_id = batch.company_id
           AND picking_type.code = 'outgoing'
           AND picking_type.warehouse_id = batch.warehouse_id
    """)
