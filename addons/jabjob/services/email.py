"""Email for employers: sign-in codes, alerts and payment receipts.

Set JABJOB_SMTP_HOST (and _PORT, _USER, _PASSWORD, _SECURITY = starttls|ssl|none) and
JABJOB_MAIL_FROM in deploy/.env. Without a host, emails are only written to the server log,
like the 'log' WhatsApp gateway, so development and tests send nothing.
"""
import html
import logging
import os

_logger = logging.getLogger(__name__)

SERVER_NAME = 'JabJob SMTP'


def configured():
    return bool(os.environ.get('JABJOB_SMTP_HOST', '').strip())


def _server(env):
    Server = env['ir.mail_server'].sudo()
    vals = {
        'name': SERVER_NAME,
        'smtp_host': os.environ['JABJOB_SMTP_HOST'].strip(),
        'smtp_port': int(os.environ.get('JABJOB_SMTP_PORT') or 587),
        'smtp_user': os.environ.get('JABJOB_SMTP_USER') or False,
        'smtp_pass': os.environ.get('JABJOB_SMTP_PASSWORD') or False,
        'smtp_encryption': {'ssl': 'ssl', 'none': 'none'}.get(
            (os.environ.get('JABJOB_SMTP_SECURITY') or '').lower(), 'starttls'),
        'smtp_authentication': 'login',
    }
    server = Server.search([('name', '=', SERVER_NAME)], limit=1)
    if not server:
        return Server.create(vals)
    changed = {k: v for k, v in vals.items() if server[k] != v}
    if changed:
        server.write(changed)
    return server


def sender():
    return (os.environ.get('JABJOB_MAIL_FROM') or 'JabJob <no-reply@jabjobs.com>').strip()


def app_url(path=''):
    base = (os.environ.get('JABJOB_APP_ORIGIN') or 'https://app.jabjobs.com').rstrip('/')
    return base + (path or '')


def send(env, to, subject, text, link=None, button=None):
    """Send one plain email. Returns True when handed to the mail server."""
    if not to:
        return False
    if not configured():
        _logger.info('JabJob email (not sent, no SMTP host) to %s: %s', to, subject)
        return False
    body = '<p style="font:15px/1.5 Arial,sans-serif">%s</p>' % html.escape(text).replace('\n', '<br>')
    if link:
        body += ('<p><a href="%s" style="display:inline-block;padding:10px 18px;border-radius:999px;'
                 'background:#C6F432;color:#141310;font:600 14px Arial,sans-serif;text-decoration:none">%s</a></p>'
                 % (html.escape(app_url(link)), html.escape(button or 'Open JabJob')))
    try:
        mail = env['mail.mail'].sudo().create({
            'subject': subject, 'body_html': body, 'email_to': to, 'email_from': sender(),
            'mail_server_id': _server(env).id, 'auto_delete': True,
        })
        mail.send(raise_exception=False)
        return True
    except Exception:  # an email problem must never break the action that triggered it
        _logger.exception('JabJob email to %s failed', to)
        return False
