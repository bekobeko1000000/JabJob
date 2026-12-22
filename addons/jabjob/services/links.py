"""Addresses for links that leave the app.

* app_base(): the web app (JABJOB_APP_ORIGIN, e.g. https://app.jabjobs.com).
* share_base(): links people share or scan: job links, skill cards, invite and referral links,
  the QR code on shared videos. The app's own address, which is always live. Set
  JABJOB_SHARE_ORIGIN=https://jabjobs.com for the shorter one, only once that domain really
  forwards to the app (docs/LAUNCH-SETUP.md): until then it opens the registrar's parking page.

The installed app's own address (https://localhost, capacitor://localhost) is never used for a
link, since it only exists inside the phone.
"""
import os
from urllib.parse import urlparse

DEFAULT_APP = 'https://app.jabjobs.com'
APP_SHELL_HOSTS = {'localhost', '127.0.0.1'}


def _request_origin():
    try:
        from odoo.http import request
    except ImportError:
        return None
    try:
        if not request:
            return None
        origin = request.httprequest.headers.get('Origin')
        if origin and urlparse(origin).hostname in APP_SHELL_HOSTS and not urlparse(origin).port:
            return DEFAULT_APP  # the phone app's built-in address
        return (origin or request.httprequest.host_url).rstrip('/')
    except RuntimeError:
        return None


def app_base(env=None):
    base = os.environ.get('JABJOB_APP_ORIGIN')
    if not base:
        base = _request_origin()
    if not base and env is not None:
        base = env['ir.config_parameter'].sudo().get_param('web.base.url')
    return (base or DEFAULT_APP).rstrip('/')


def share_base(env=None):
    base = os.environ.get('JABJOB_SHARE_ORIGIN')
    if base:
        return base.rstrip('/')
    return app_base(env)
