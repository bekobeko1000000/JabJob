"""The "read" fields are now called "is_read" (a field named read hides the ORM's read())."""
from odoo.tools.sql import column_exists, rename_column


def migrate(cr, version):
    for table in ('jabjob_message', 'jabjob_inbox', 'jabjob_notification'):
        if column_exists(cr, table, 'read') and not column_exists(cr, table, 'is_read'):
            rename_column(cr, table, 'read', 'is_read')
