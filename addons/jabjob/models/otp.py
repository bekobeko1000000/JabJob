import hashlib
import hmac
import re
import secrets
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessDenied, UserError

OTP_TTL_MINUTES = 10
OTP_MAX_ATTEMPTS = 5
OTP_MAX_PER_HOUR = 5


def normalise_phone(phone):
    """Keep a leading + and digits only. '+20 100 123 4567' -> '+201001234567'."""
    if not phone:
        raise UserError('Enter your phone number.')
    phone = phone.strip()
    plus = phone.startswith('+') or phone.startswith('00')
    digits = re.sub(r'\D', '', phone)
    if phone.startswith('00'):
        digits = digits[2:]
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

    def _hash(self, phone, code):
        secret = self.env['ir.config_parameter'].sudo().get_param('database.secret', 'jabjob')
        return hmac.new(secret.encode(), f'{phone}:{code}'.encode(), hashlib.sha256).hexdigest()

    @api.model
    def issue(self, phone):
        phone = normalise_phone(phone)
        hour_ago = fields.Datetime.now() - timedelta(hours=1)
        if self.sudo().search_count([('phone', '=', phone), ('create_date', '>=', hour_ago)]) >= OTP_MAX_PER_HOUR:
            raise UserError('Too many codes requested. Please wait a while and try again.')
        code = f'{secrets.randbelow(10 ** 6):06d}'
        self.sudo().create({
            'phone': phone,
            'code_hash': self._hash(phone, code),
            'expires': fields.Datetime.now() + timedelta(minutes=OTP_TTL_MINUTES),
        })
        self.env['jabjob.notification'].notify(
            None, 'otp', f'Your JabJob code is {code}. It expires in {OTP_TTL_MINUTES} minutes.',
            phone=phone, channel='sms', secret=code)
        return phone, code

    @api.model
    def verify(self, phone, code, consume=True):
        phone = normalise_phone(phone)
        otp = self.sudo().search([('phone', '=', phone), ('used', '=', False),
                                  ('expires', '>', fields.Datetime.now())], limit=1)
        if not otp or otp.attempts >= OTP_MAX_ATTEMPTS:
            return False
        if not hmac.compare_digest(otp.code_hash, self._hash(phone, (code or '').strip())):
            otp.attempts += 1
            return False
        if consume:
            otp.used = True
        return True
