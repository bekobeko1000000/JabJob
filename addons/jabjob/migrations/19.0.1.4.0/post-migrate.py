"""Jobs opened before plans existed: their first publish date is their creation date."""


def migrate(cr, version):
    cr.execute("""
        UPDATE hr_job SET jabjob_published_date = create_date
         WHERE jabjob_published_date IS NULL AND jabjob_state IN ('published', 'closed')
    """)
