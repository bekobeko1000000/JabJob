import uuid

from odoo import SUPERUSER_ID, api, fields, models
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
                user._jabjob_erase_candidate(cand)
            org = partner.commercial_partner_id
            if partner.jabjob_role == 'employer':
                others = self.sudo().search([('partner_id', 'child_of', org.id), ('id', '!=', user.id)])
                if not others:  # last person of the company: nobody is left to answer applicants
                    self.env['hr.job'].sudo().search([('employer_id', '=', org.id),
                                                      ('jabjob_state', 'in', ('published', 'pending'))]).action_jabjob_close()
                    org.sudo().write({'jabjob_odoo_key': False, 'jabjob_odoo_login': False, 'jabjob_verify_doc': False})
            self.env['jabjob.notification'].sudo().search([('partner_id', '=', partner.id)]).write(
                {'phone': False, 'body': '(deleted)'})
            for model in ('jabjob.inbox', 'jabjob.push.device'):
                self.env[model].sudo().with_context(active_test=False).search([('user_id', '=', user.id)]).unlink()
            self.env['jabjob.otp'].sudo().search([('phone', '=', user.login)]).unlink()
            partner.message_ids.sudo().unlink()
            tag = uuid.uuid4().hex[:10]
            user.write({'login': f'deleted-{tag}', 'active': False})
            partner.write({'name': 'Deleted user', 'phone': False, 'email': False, 'active': False,
                           'image_1920': False, 'jabjob_email_verified': False,
                           'jabjob_role': False, 'comment': f'Account deleted on request {fields.Date.today()}'})

    def _jabjob_erase_candidate(self, cand):
        """Everything a candidate told us or recorded, here and in the employers' copies. What stays is
        that somebody applied to a job and how it ended."""
        apps = cand.applicant_ids.with_context(active_test=False)
        videos = cand.video_ids | self.env['jabjob.video'].sudo().search([('applicant_id', 'in', apps.ids)])
        videos.filtered(lambda v: v.state != 'deleted').action_delete()
        videos.write({'feedback_private': False, 'communication_reason': False, 'clip_label': False})
        # What employers were told about this person, and what was said between them
        self.env['jabjob.cv.invite'].sudo().search([('applicant_id', 'in', apps.ids)]).unlink()
        self.env['jabjob.inbox'].sudo().search([('applicant_id', 'in', apps.ids)]).unlink()
        self.env['jabjob.message'].sudo().search(
            [('applicant_id', 'in', apps.ids), ('side', '=', 'candidate')]).write({'body': '(deleted)'})
        self.env['jabjob.interview'].sudo().search([('applicant_id', 'in', apps.ids)]).write({
            'transcript_json': '[]', 'live_json': '{}', 'report_json': '{}', 'notes': False, 'consent_ip': False,
            'report_token': False})
        self.env['jabjob.slot'].sudo().search(
            [('applicant_id', 'in', apps.ids), ('start', '>', fields.Datetime.now())]).write({'applicant_id': False})
        self.env['ir.attachment'].sudo().search(
            [('res_model', '=', 'hr.applicant'), ('res_id', 'in', apps.ids), ('res_field', '=', False)]).unlink()
        apps.write({'partner_name': 'Deleted user', 'email_from': False, 'partner_phone': False,
                    'employer_notes': False, 'offer_answer_note': False, 'active': False})
        (apps.message_ids | cand.message_ids).sudo().unlink()
        # The profile
        for name in ('experience_ids', 'education_ids', 'language_line_ids', 'portfolio_ids', 'saved_job_ids',
                     'alert_ids', 'follow_ids'):
            cand.with_context(active_test=False)[name].unlink()
        self.env['jabjob.vesume.view'].sudo().search([('candidate_id', '=', cand.id)]).unlink()
        self.env['jabjob.talent.mark'].sudo().search([('candidate_id', '=', cand.id)]).unlink()
        empty = {name: False for name in (
            'area_id', 'availability', 'start_date', 'experience', 'pay_min', 'pay_max', 'career_level',
            'years_experience', 'job_titles', 'job_type_ids', 'education_level', 'birth_year', 'nationality_id',
            'military_status', 'driving_licence', 'has_car', 'gender', 'playing_age_min', 'playing_age_max',
            'height_cm', 'look', 'accents', 'headline', 'main_vesume_id', 'featured_until')}
        cand.write(dict(empty, active=False, skill_card_public=False, job_status='not_looking',
                        role_ids=[(5, 0, 0)], skill_ids=[(5, 0, 0)], category_ids=[(5, 0, 0)]))
