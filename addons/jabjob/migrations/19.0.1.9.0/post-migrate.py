"""Compress videos that never were: recorded before compression existed, or whose compression
failed once. Browsers like Chrome record WebM, which iPhones can't play; the MP4 plays everywhere."""


def migrate(cr, version):
    cr.execute("""
        UPDATE jabjob_video SET processing_state = 'pending'
         WHERE (processing_state IS NULL OR processing_state IN ('failed', 'skipped'))
           AND state IN ('uploaded', 'published')
    """)
