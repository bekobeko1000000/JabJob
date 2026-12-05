import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class JabjobNotification(models.Model):
    """Outbox for WhatsApp / SMS messages.

    The MVP ships with a 'log' gateway: messages are stored here and written
    to the server log, so the whole flow can be tested without a provider.
    Plug a real gateway into _deliver().
    """
    _name = 'jabjob.notification'
    _description = 'WhatsApp / SMS message'
    _order = 'id desc'

    partner_id = fields.Many2one('res.partner', index=True)
    phone = fields.Char()
    kind = fields.Char(index=True)
    body = fields.Text(required=True)
    applicant_id = fields.Many2one('hr.applicant', ondelete='set null')
    channel = fields.Selection([('whatsapp', 'WhatsApp'), ('sms', 'SMS')], default='whatsapp')
    state = fields.Selection([('queued', 'Queued'), ('sent', 'Sent'), ('failed', 'Failed')], default='queued')
    read = fields.Boolean(help='Read in the web app.')

    @api.model
    def notify(self, partner, kind, body, applicant=None, phone=None, channel='whatsapp'):
        msg = self.sudo().create({
            'partner_id': partner.id if partner else False,
            'phone': phone or (partner.phone if partner else False),
            'kind': kind,
            'body': body,
            'applicant_id': applicant.id if applicant else False,
            'channel': channel,
        })
        msg._deliver()
        return msg

    def _deliver(self):
        gateway = self.env['ir.config_parameter'].sudo().get_param('jabjob.message_gateway', 'log')
        for msg in self:
            if gateway == 'log':
                _logger.info('[JabJob %s to %s] %s', msg.channel, msg.phone, msg.body)
                msg.state = 'sent'
            else:
                _logger.warning('Unknown message gateway %s; message %s left queued', gateway, msg.id)
