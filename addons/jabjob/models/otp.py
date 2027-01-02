import hashlib
import os
import hmac
import re
import secrets
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessDenied, UserError

from ..services import texts

OTP_TTL_MINUTES = 10
OTP_MAX_ATTEMPTS = 5
OTP_MAX_PER_HOUR = 5
# Mobile networks and offices put many people behind one address: a low limit here would lock out
# candidates who all open the same job link.
OTP_MAX_PER_IP_HOUR = 60


def otp_channel():
    """How sign-in codes are sent: JABJOB_OTP_CHANNEL=whatsapp (e.g. with WaPilot) or sms (default)."""
    return 'whatsapp' if os.environ.get('JABJOB_OTP_CHANNEL', '').strip().lower() == 'whatsapp' else 'sms'


def sms_resend_available(env):
    """Codes normally go by WhatsApp, and a real SMS gateway is set up: the code screen
    offers "Send by SMS instead" for people whose WhatsApp message did not arrive."""
    from ..services import messaging
    return otp_channel() == 'whatsapp' and messaging.can_send(env, 'sms')


def normalise_phone(phone):
    """Keep a leading + and digits only. '+20 100 123 4567' -> '+201001234567'."""
    if not phone:
        raise UserError('Enter your phone number.')
    phone = phone.strip()
    plus = phone.startswith('+') or phone.startswith('00')
    digits = re.sub(r'\D', '', phone)
    if phone.startswith('00'):
        digits = digits[2:]
    elif not plus and digits.startswith('0'):
        # A local number (e.g. 0100 123 4567 in Egypt): add the launch country's code, so the
        # same phone is one account however it is typed and SMS can reach it.
        cc = os.environ.get('JABJOB_DEFAULT_COUNTRY_CODE', '20').lstrip('+')
        if cc:
            digits, plus = cc + digits[1:], True
    if len(digits) < 8 or len(digits) > 15:
        raise UserError('That phone number does not look right.')
    return ('+' if plus else '') + digits


class JabjobOtp(models.Model):
    """One-time codes for phone sign-in. Codes are stored hashed."""
    _name = 'jabjob.otp'
    _description = 'Phone sign-in code'
    _order = 'id desc'

    phone = fields.Char(required=True, index=True)
    code_hash = fields.Char(required=True)
    expires = fields.Datetime(required=True)
    attempts = fields.Integer(default=0)
    used = fields.Boolean(default=False)
    ip = fields.Char('Requested from', index=True)
    sent = fields.Boolean('Sent by message', default=True)
    purpose = fields.Char(help='Empty: signing in. Otherwise what this code confirms, e.g. an email address.')

    def _hash(self, phone, code, purpose=None):
        secret = self.env['ir.config_parameter'].sudo().get_param('database.secret', 'jabjob')
        return hmac.new(secret.encode(), f'{phone}:{code}:{purpose}'.encode() if purpose else f'{phone}:{code}'.encode(), hashlib.sha256).hexdigest()

    @api.model
    def issue(self, phone, ip=None, send=True, lang='en', email=None, channel=None, purpose=None):
        """Create a code for this phone and text it (send=False: test numbers, shown on screen).

        channel: 'sms' or 'whatsapp' to override JABJOB_OTP_CHANNEL (the "Send by SMS instead" button).
        Limits keep SMS costs and abuse down: 5 codes an hour per phone, 60 per address, and
        real messages only to the countries in JABJOB_SMS_COUNTRIES (default Egypt and UAE).
        """
        phone = normalise_phone(phone)
        hour_ago = fields.Datetime.now() - timedelta(hours=1)
        if send:
            # Limits count only real messages (they cost money and can be abused); test numbers
            # get their code on screen and are not limited.
            sent = [('create_date', '>=', hour_ago), ('sent', '=', True)]
            if self.sudo().search_count([('phone', '=', phone)] + sent) >= OTP_MAX_PER_HOUR:
                raise UserError('Too many codes requested. Please wait a while and try again.')
            if ip and self.sudo().search_count([('ip', '=', ip)] + sent) >= OTP_MAX_PER_IP_HOUR:
                raise UserError('Too many codes requested. Please wait a while and try again.')
            countries = [] if email else [c.strip().lstrip('+') for c in
                         os.environ.get('JABJOB_SMS_COUNTRIES', '20,971').split(',') if c.strip()]
            if countries and not any(phone.startswith('+' + c) for c in countries):
                raise UserError('JabJob is not available for phone numbers from this country yet.')
        code = f'{secrets.randbelow(10 ** 6):06d}'
        self.sudo().create({
            'phone': phone,
            'code_hash': self._hash(phone, code, purpose),
            'purpose': purpose or False,
            'expires': fields.Datetime.now() + timedelta(minutes=OTP_TTL_MINUTES),
            'ip': ip,
            'sent': bool(send),
        })
        if send and email:
            # Email sign-in: the code is keyed to the account's phone login but sent to its email.
            from ..services import email as mailer
            mailer.send(self.env, email, texts.text('email_code_subject', lang),
                        texts.text('email_code', lang, code=code, minutes=OTP_TTL_MINUTES))
        elif send:
            self.env['jabjob.notification'].notify(
                None, 'otp', texts.text('otp', lang, code=code, minutes=OTP_TTL_MINUTES),
                phone=phone, channel=channel or otp_channel(), secret=code)
        return phone, code

    @api.model
    def verify(self, phone, code, consume=True, purpose=None):
        phone = normalise_phone(phone)
        # Any code that is still valid works: after "Send again" the first message often arrives
        # late, and people type the one they see. Wrong tries count on the newest code.
        valid = self.sudo().search([('phone', '=', phone), ('used', '=', False), ('purpose', '=', purpose or False),
                                    ('expires', '>', fields.Datetime.now())])
        newest = valid[:1]
        if not newest or newest.attempts >= OTP_MAX_ATTEMPTS:
            return False
        digest = self._hash(phone, str(code or '').strip(), purpose)
        if not any(hmac.compare_digest(otp.code_hash, digest) for otp in valid):
            newest.attempts += 1
            return False
        if consume:
            valid.used = True
        return True
