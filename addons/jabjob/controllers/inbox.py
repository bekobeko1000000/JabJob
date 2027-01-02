from odoo import http
from odoo.http import request

from .common import ApiError, api, body, current_role, route, to_ids


class JabjobInboxApi(http.Controller):
    """Notifications centre: the bell in the app."""

    @route('/inbox')
    @api
    def inbox(self, limit=40, before=None, **_kw):
        if not current_role():
            raise ApiError('Sign in first.', 401, 'auth')
        domain = [('user_id', '=', request.env.user.id)]
        if before:
            domain.append(('id', '<', int(before)))
        Inbox = request.env['jabjob.inbox'].sudo()
        items = Inbox.search(domain, limit=min(int(limit or 40), 100))
        return {'items': items.to_api(), 'unread': Inbox.unread_count(request.env.user)}

    @route('/inbox/unread')
    @api
    def unread(self):
        user = request.env.user
        return {'unread': request.env['jabjob.inbox'].sudo().unread_count(user),
                'unread_chats': request.env['jabjob.message'].sudo().unread_for(user, current_role())}

    @route('/inbox/read', methods=['POST'])
    @api
    def mark_read(self):
        data = body()
        domain = [('user_id', '=', request.env.user.id), ('is_read', '=', False)]
        if not data.get('all'):
            domain.append(('id', 'in', to_ids(data.get('ids'))))
        Inbox = request.env['jabjob.inbox'].sudo()
        Inbox.search(domain).write({'is_read': True})
        return {'unread': Inbox.unread_count(request.env.user)}
