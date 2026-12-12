def migrate(cr, version):
    cr.execute("""
        ALTER TABLE gs25_receiving_exception_line
        DROP CONSTRAINT IF EXISTS gs25_receiving_exception_line_unique_source_revision
    """)
