from odoo import http
from odoo.http import request

from .common import ApiError, api, body, route


class JabjobPushApi(http.Controller):
    """Installed app: link the phone's push token to the signed-in account."""

    @route('/push/register', methods=['POST'])
    @api
    def register(self):
        data = body()
        token = (data.get('token') or '').strip()
        platform = data.get('platform')
        if not token or len(token) > 500 or platform not in ('android', 'ios'):
            raise ApiError('Send a push token and platform (android or ios).')
        request.env['jabjob.push.device'].sudo().register(request.env.user, token, platform)
        return {'ok': True}

    @route('/push/unregister', methods=['POST'])
    @api
    def unregister(self):
        request.env['jabjob.push.device'].sudo().unregister(request.env.user, (body().get('token') or '').strip())
        return {'ok': True}
