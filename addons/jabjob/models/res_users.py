import uuid

from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import AccessDenied, UserError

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
        if lang:
            partner_vals['jabjob_lang'] = 'ar' if lang.startswith('ar') else 'en'
        if lang and self.env['res.lang']._lang_get(lang):
            partner_vals['lang'] = lang
        invite = self.env['jabjob.team.invite'].pending_for(phone) if role == 'employer' else None
        if role == 'employer' and not invite:
            company = self.env['res.partner'].sudo().create({
                'name': company_name or name or phone, 'is_company': True, 'jabjob_role': 'employer'})
            partner_vals.update(parent_id=company.id, jabjob_team_role='owner')
        partner = self.env['res.partner'].sudo().create(partner_vals)
        if invite:
            invite.accept(partner)
        user = Users.create({
            'name': partner.name,
            'login': phone,
            'partner_id': partner.id,
            'group_ids': [(6, 0, [portal.id])],
        })
        if role == 'candidate':
            self.env['jabjob.candidate'].sudo().create({'partner_id': partner.id, 'user_id': user.id})
        return user

    def jabjob_sides(self):
        """The sides of JabJob this phone number is registered for. A session is only ever on one."""
        self.ensure_one()
        partner = self.partner_id.sudo()
        sides = {partner.jabjob_role} - {False}
        if self.env['jabjob.candidate'].sudo().search_count([('user_id', '=', self.id)], limit=1):
            sides.add('candidate')
        if partner.parent_id.is_company and partner.parent_id.jabjob_role == 'employer':
            sides.add('employer')
        return sides

    def jabjob_open_side(self, side, company_name=None, consented=False):
        """Register this number for the other side too (sudo, after its code was checked)."""
        self.ensure_one()
        partner = self.partner_id.sudo()
        if side == 'candidate':
            if not consented:
                raise UserError('Please accept the terms to use JabJob as a candidate.')
            self.env['jabjob.candidate'].sudo().create({
                'partner_id': partner.id, 'user_id': self.id, 'consent_date': fields.Datetime.now()})
            return
        invite = self.env['jabjob.team.invite'].pending_for(partner.phone or self.login)
        if invite:
            invite.accept(partner)
        else:
            if not (company_name or '').strip():
                raise UserError('Please tell us your company name.')
            partner.parent_id = self.env['res.partner'].sudo().create(
                {'name': company_name.strip(), 'is_company': True, 'jabjob_role': 'employer'})
            partner.jabjob_team_role = 'owner'
        partner.jabjob_role = 'employer'

    def jabjob_delete_account(self):
        """Delete a JabJob account at the person's request (app stores require it in the app).

        Videos are deleted from storage, the candidate profile is removed, applications keep
        only an anonymous placeholder so employers' hiring history adds up, and the user can no
        longer sign in. The phone number becomes free for a new account.
        """
        # As the system user: Odoo refuses to deactivate the account that is making the request.
        for user in self.with_env(self.env(user=SUPERUSER_ID, su=True)):
            partner = user.partner_id
            candidate = self.env['jabjob.candidate'].sudo().with_context(active_test=False).search(
                [('partner_id', '=', partner.id)])
            for cand in candidate:
                cand.video_ids.filtered(lambda v: v.state != 'deleted').action_delete()
                self.env['jabjob.cv.invite'].sudo().search(
                    [('applicant_id', 'in', cand.applicant_ids.with_context(active_test=False).ids)]).unlink()
                cand.applicant_ids.with_context(active_test=False).write({
                    'partner_name': 'Deleted user', 'email_from': False, 'partner_phone': False,
                    'active': False})
                cand.write({'active': False, 'skill_card_public': False})
            org = partner.commercial_partner_id
            if partner.jabjob_role == 'employer' and org != partner:
                others = self.sudo().search([('partner_id', 'child_of', org.id), ('id', '!=', user.id)])
                if not others:  # last person of the company: close its open jobs
                    self.env['hr.job'].sudo().search([('employer_id', '=', org.id),
                                                      ('jabjob_state', '=', 'published')]).action_jabjob_close()
            self.env['jabjob.notification'].sudo().search([('partner_id', '=', partner.id)]).write(
                {'phone': False, 'body': '(deleted)'})
            tag = uuid.uuid4().hex[:10]
            user.write({'login': f'deleted-{tag}', 'active': False})
            partner.write({'name': 'Deleted user', 'phone': False, 'email': False, 'active': False,
                           'jabjob_role': False, 'comment': f'Account deleted on request {fields.Date.today()}'})
