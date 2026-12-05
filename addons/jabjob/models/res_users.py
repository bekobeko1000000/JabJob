from odoo import api, models
from odoo.exceptions import AccessDenied

from .otp import normalise_phone


class ResUsers(models.Model):
    _inherit = 'res.users'

    def _check_credentials(self, credential, env):
        """Allow sign-in with a phone one-time code (credential type 'jabjob_otp')."""
        if credential.get('type') == 'jabjob_otp':
            user = self.env.user
            if not user.partner_id.jabjob_role:
                raise AccessDenied()
            if not self.env['jabjob.otp'].sudo().verify(user.login, credential.get('code')):
                raise AccessDenied()
            return {'uid': user.id, 'auth_method': 'jabjob_otp', 'mfa': 'skip'}
        return super()._check_credentials(credential, env)

    @api.model
    def jabjob_signup(self, phone, role, name, company_name=None, lang=None):
        """Create a portal user for a candidate or employer (sudo)."""
        phone = normalise_phone(phone)
        if role not in ('candidate', 'employer'):
            raise AccessDenied()
        Users = self.sudo().with_context(no_reset_password=True, mail_create_nosubscribe=True)
        portal = self.env.ref('base.group_portal')
        partner_vals = {'name': name or phone, 'phone': phone, 'jabjob_role': role}
        if lang and self.env['res.lang']._lang_get(lang):
            partner_vals['lang'] = lang
        if role == 'employer':
            company = self.env['res.partner'].sudo().create({
                'name': company_name or name or phone, 'is_company': True, 'jabjob_role': 'employer'})
            partner_vals['parent_id'] = company.id
        partner = self.env['res.partner'].sudo().create(partner_vals)
        user = Users.create({
            'name': partner.name,
            'login': phone,
            'partner_id': partner.id,
            'group_ids': [(6, 0, [portal.id])],
        })
        if role == 'candidate':
            self.env['jabjob.candidate'].sudo().create({'partner_id': partner.id, 'user_id': user.id})
        return user
