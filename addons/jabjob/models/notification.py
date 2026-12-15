import logging

from odoo import api, fields, models

from ..services import messaging
from .demo import is_demo

_logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3


class JabjobNotification(models.Model):
    """Outbox for WhatsApp and SMS messages.

    Every message is stored here, then sent through the gateway set for its
    channel (see services/messaging.py). The default 'log' gateway is a dev
    stub that only writes to the server log. Failed messages are retried by a
    scheduled action, and a failed WhatsApp message can fall back to SMS.
    """
    _name = 'jabjob.notification'
    _description = 'WhatsApp / SMS message'
    _order = 'id desc'

    partner_id = fields.Many2one('res.partner', index=True)
    phone = fields.Char()
    kind = fields.Char(index=True)
    body = fields.Text(required=True, help='Stored text. Secrets such as sign-in codes are masked.')
    applicant_id = fields.Many2one('hr.applicant', ondelete='set null')
    channel = fields.Selection([('whatsapp', 'WhatsApp'), ('sms', 'SMS')], default='whatsapp')
    state = fields.Selection([('queued', 'Queued'), ('sent', 'Sent'), ('failed', 'Failed')], default='queued', index=True)
    gateway = fields.Char(readonly=True)
    provider_ref = fields.Char('Provider message id', readonly=True)
    attempts = fields.Integer(readonly=True)
    error = fields.Text(readonly=True)
    sent_at = fields.Datetime(readonly=True)
    retryable = fields.Boolean(default=True, help='Off for messages with secrets, which are never stored in clear.')
    read = fields.Boolean(help='Read in the web app.')

    @api.model
    def notify(self, partner, kind, body, applicant=None, phone=None, channel='whatsapp', secret=None, link=None):
        """Queue and send a message.

        ``secret``: a value inside ``body`` (e.g. a sign-in code) that is sent
        but never stored; the stored copy has it masked and is not retried.
        """
        stored = body.replace(secret, '•' * len(secret)) if secret else body
        msg = self.sudo().create({
            'partner_id': partner.id if partner else False,
            'phone': phone or (partner.phone if partner else False),
            'kind': kind,
            'body': stored,
            'applicant_id': applicant.id if applicant else False,
            'channel': channel,
            'retryable': not secret,
        })
        demo = is_demo(self.env, partner, applicant)
        msg._deliver(text=body, secret=secret)
        if partner and not secret:
            # The bell in the app, and a push to the person's phones
            link = link or self._link_for(kind, applicant)
            inbox = self.env['jabjob.inbox'].sudo().post_partner(partner, kind, body, link=link, applicant=applicant)
            if not demo:
                self.env['jabjob.push.device'].sudo().notify_partner(
                    partner, kind, body, title=inbox[:1].title or None, path=link)
        return msg

    @api.model
    def _link_for(self, kind, applicant=None):
        if applicant and kind in ('questions', 'round2', 'round2_booked', 'hired', 'not_selected', 'shortlisted',
                                  'interview_reminder', 'offer'):
            return f'/me/applications/{applicant.id}'
        return {'payment': '/employer/plan', 'video_hidden': '/me/vesumes'}.get(kind, '/inbox')

    def _deliver(self, text=None, secret=None):
        fallback = messaging.setting(self.env, 'sms_fallback') in ('1', 'True', 'true')
        for msg in self:
            if is_demo(self.env, msg.partner_id, msg.applicant_id):
                # Demo data: nothing leaves the server
                msg.write({'state': 'sent', 'gateway': 'demo', 'error': False, 'sent_at': fields.Datetime.now()})
                continue
            body = text if text is not None else msg.body
            msg.attempts += 1
            try:
                name, ref = messaging.send(self.env, msg.channel, msg.phone, body, msg.kind, msg.id, secret=secret)
            except messaging.GatewayError as e:
                _logger.warning('JabJob %s message %s failed: %s', msg.channel, msg.id, e)
                if msg.channel == 'whatsapp' and fallback:
                    try:
                        name, ref = messaging.send(self.env, 'sms', msg.phone, body, msg.kind, msg.id, secret=secret)
                        msg.write({'state': 'sent', 'channel': 'sms', 'gateway': name, 'provider_ref': ref,
                                   'sent_at': fields.Datetime.now(), 'error': 'WhatsApp failed, sent by SMS: %s' % e})
                        continue
                    except messaging.GatewayError as e2:
                        e = '%s; SMS fallback: %s' % (e, e2)
                msg.write({'state': 'failed', 'error': str(e), 'gateway': messaging.gateway_for(self.env, msg.channel)})
                continue
            msg.write({'state': 'sent', 'gateway': name, 'provider_ref': ref, 'error': False,
                       'sent_at': fields.Datetime.now()})

    def action_retry(self):
        self.filtered(lambda m: m.state != 'sent' and m.retryable)._deliver()

    @api.model
    def _cron_retry_failed(self):
        msgs = self.search([('state', 'in', ('queued', 'failed')), ('retryable', '=', True),
                            ('attempts', '<', MAX_ATTEMPTS)], limit=200, order='id')
        msgs._deliver()
