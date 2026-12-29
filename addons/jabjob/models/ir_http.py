"""Keep people signed in to the app.

Odoo is built for office browsers: a sign-in lasts 7 days, and every 3 hours the session id
changes, with the old one refused 2 minutes later. On a phone, the reply that carries the new id
is easily lost (weak signal, the app closed or put away in the middle), and the person is then
signed out. So candidates and employers keep one session id, renewed as they use the app.
Staff, who can open the Odoo back office, keep Odoo's own rules and the 7 days.
"""
import time

from odoo import api, models
from odoo.http import SESSION_LIFETIME, SESSION_ROTATION_INTERVAL, SessionExpiredException, request

API_PATH = '/api/jabjob/'
LIFETIME_PARAM = 'sessions.max_inactivity_seconds'
# How long someone can stay away from the app and still be signed in
APP_SESSION_LIFETIME = 60 * 60 * 24 * 90
# Renew well before Odoo would change the session id
RENEW_AFTER = SESSION_ROTATION_INTERVAL // 2


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @api.model
    def _jabjob_set_session_lifetime(self):
        """Called at every module update: 90 days, unless someone chose another value."""
        params = self.env['ir.config_parameter'].sudo()
        if not params.get_param(LIFETIME_PARAM):
            params.set_param(LIFETIME_PARAM, str(APP_SESSION_LIFETIME))

    @classmethod
    def _authenticate_explicit(cls, auth):
        session = request.session
        age = time.time() - session.get('create_time', 0)
        if session.uid and age > SESSION_LIFETIME and request.env['res.users'].sudo().browse(session.uid)._is_internal():
            # The 90 days are for the app only. Any use changes create_time (see Odoo's rotation),
            # so this is a staff session nobody used for a week.
            session.logout(keep_db=True)
            request.env = api.Environment(request.env.cr, None, session.context)
        super()._authenticate_explicit(auth)
        if session.uid and age > RENEW_AFTER and request.httprequest.path.startswith(API_PATH) \
                and not request.env['res.users'].sudo().browse(session.uid)._is_internal():
            # Saves the session and sends the cookie again, both good for another 90 days
            session['create_time'] = time.time()

    @classmethod
    def _handle_error(cls, exception):
        if isinstance(exception, SessionExpiredException) and request.httprequest.path.startswith(API_PATH):
            # Odoo would redirect to its own login page, which the app can't read
            return request.make_json_response(
                {'error': {'code': 'signed_out', 'message': 'Please sign in again.'}}, status=401)
        return super()._handle_error(exception)
