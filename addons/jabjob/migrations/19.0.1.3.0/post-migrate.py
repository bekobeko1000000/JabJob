"""Queue videos recorded before compression existed, so they get an MP4 and a thumbnail too."""


def migrate(cr, version):
    cr.execute("""
        UPDATE jabjob_video SET processing_state = 'pending'
         WHERE processing_state IS NULL AND state IN ('uploaded', 'published')
    """)
