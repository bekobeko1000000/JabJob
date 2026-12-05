"""Phones typed in local form (0100 123 4567) are now stored with the country code
(+20 100 123 4567). Move accounts created before that, so people keep their account."""
import os


def migrate(cr, version):
    cc = os.environ.get('JABJOB_DEFAULT_COUNTRY_CODE', '20').lstrip('+')
    if not cc:
        return
    cr.execute("""
        UPDATE res_users u SET login = '+' || %s || substr(u.login, 2)
         WHERE u.login ~ '^0[1-9][0-9]{6,13}$'
           AND NOT EXISTS (SELECT 1 FROM res_users o WHERE o.login = '+' || %s || substr(u.login, 2))
    """, (cc, cc))
    cr.execute("""
        UPDATE res_partner SET phone = '+' || %s || substr(phone, 2)
         WHERE phone ~ '^0[1-9][0-9]{6,13}$'
    """, (cc,))
