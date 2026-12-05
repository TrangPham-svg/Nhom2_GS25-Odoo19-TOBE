def migrate(cr, version):
    if not version:
        return

    # Backfill from the lot where the historical source identifies its company.
    # A shared lot is assigned only when the creator has a single allowed company.
    cr.execute("ALTER TABLE gs25_date_check_record ADD COLUMN IF NOT EXISTS company_id integer")
    cr.execute("""
        UPDATE gs25_date_check_record AS report SET company_id = lot.company_id
          FROM stock_lot AS lot
         WHERE report.lot_id = lot.id AND report.company_id IS NULL AND lot.company_id IS NOT NULL
    """)
    cr.execute("""
        UPDATE gs25_date_check_record AS report SET company_id = membership.company_id
          FROM (
              SELECT user_id, min(cid) AS company_id FROM res_company_users_rel
               GROUP BY user_id HAVING count(*) = 1
          ) AS membership
         WHERE report.create_uid = membership.user_id AND report.company_id IS NULL
    """)
