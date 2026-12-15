import logging

from odoo import api, fields, models

from ..services import push
from .demo import is_demo

_logger = logging.getLogger(__name__)

# Screen a tapped notification opens, by message kind
OPEN_PATH = {
    'questions': '/me/applications',
    'round2': '/me/applications',
    'round2_booked': '/me/applications',
    'hired': '/me/applications',
    'not_selected': '/me/applications',
    'shortlisted': '/me/applications',
    'payment': '/employer/plan',
    'new_applicant': '/employer',
    'answers_in': '/employer',
    'slot_booked': '/employer/calendar',
    'chat': '/inbox',
    'interview_reminder': '/inbox',
    'job_alert': '/jobs',
}


class JabjobPushDevice(models.Model):
    _name = 'jabjob.push.device'
    _description = 'Phone that receives push notifications'
    _order = 'last_seen desc'

    user_id = fields.Many2one('res.users', required=True, ondelete='cascade', index=True)
    partner_id = fields.Many2one(related='user_id.partner_id', store=True, index=True)
    token = fields.Char(required=True, index=True)
    platform = fields.Selection([('android', 'Android'), ('ios', 'iPhone')], required=True)
    active = fields.Boolean(default=True)
    last_seen = fields.Datetime(default=fields.Datetime.now)
    sent_count = fields.Integer()
    last_error = fields.Char()

    _token_uniq = models.Constraint('unique(token)', 'This push token is already registered.')

    @api.model
    def register(self, user, token, platform):
        """Link a phone to the signed-in account (a phone moves with whoever signs in on it)."""
        dev = self.with_context(active_test=False).search([('token', '=', token)], limit=1)
        vals = {'user_id': user.id, 'platform': platform, 'active': True, 'last_seen': fields.Datetime.now()}
        if dev:
            dev.write(vals)
        else:
            dev = self.create(dict(vals, token=token))
        return dev

    @api.model
    def unregister(self, user, token):
        self.search([('token', '=', token), ('user_id', '=', user.id)]).write({'active': False})

    @api.model
    def notify_partner(self, partner, kind, body, title=None, path=None):
        """Push ``body`` to every phone of this person. Never raises: WhatsApp/SMS is the
        message of record, push is a quicker extra."""
        if not partner or is_demo(self.env, partner):
            return 0
        sent = 0
        for dev in self.sudo().search([('partner_id', '=', partner.id)]):
            if not push.configured(dev.platform):
                continue
            try:
                push.send(dev.platform, dev.token, title or 'JabJob', body,
                          {'path': path or OPEN_PATH.get(kind, '/inbox'), 'kind': kind})
                dev.write({'sent_count': dev.sent_count + 1, 'last_error': False})
                sent += 1
            except push.InvalidToken as exc:
                dev.write({'active': False, 'last_error': str(exc)[:200]})
            except Exception as exc:  # network, credentials: keep the device, note the error
                _logger.warning('Push to device %s failed: %s', dev.id, exc)
                dev.write({'last_error': str(exc)[:200]})
        return sent
