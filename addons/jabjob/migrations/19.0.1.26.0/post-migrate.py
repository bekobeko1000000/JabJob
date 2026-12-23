"""Convert the videos again: phone recordings could become MP4s with 1000 frames a second (services/media.py),
which iPhones can't play. The current file keeps playing until its new copy is ready."""


def migrate(cr, version):
    cr.execute("""
        UPDATE jabjob_video SET processing_state = 'pending'
         WHERE processing_state IN ('done', 'failed') AND state IN ('uploaded', 'published')
    """)
