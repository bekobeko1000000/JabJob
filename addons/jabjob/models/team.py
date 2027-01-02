import re
import secrets
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from .otp import normalise_phone

INVITES_PER_DAY = 20
TEAM_ROLES = [('owner', 'Owner'), ('recruiter', 'Recruiter'), ('viewer', 'Viewer')]
SIZES = [('1-10', '1-10'), ('11-50', '11-50'), ('51-200', '51-200'), ('201-1000', '201-1,000'),
         ('1000+', '1,000+')]


def verification_required(env):
    """Employers must be verified before a job goes live (JABJOB_VERIFY_EMPLOYERS=0 turns it off)."""
    import os
    return os.environ.get('JABJOB_VERIFY_EMPLOYERS', '1') != '0'


def _slugify(name):
    base = re.sub(r'[^a-z0-9]+', '-', (name or '').lower()).strip('-')[:40]
    return base or 'company'


class ResPartnerCompany(models.Model):
    _inherit = 'res.partner'

    # The person's place in their company's hiring team. The first employer is the owner.
    jabjob_team_role = fields.Selection(TEAM_ROLES, string='Hiring team role')
    # Company page (on the company partner)
    jabjob_slug = fields.Char('Company page link', index=True, copy=False)
    jabjob_about = fields.Text('About the company')
    jabjob_industry = fields.Char('Industry')
    jabjob_size = fields.Selection(SIZES, string='Company size')
    jabjob_photo_ids = fields.One2many('jabjob.company.photo', 'org_id', string='Company photos')
    jabjob_benefits = fields.Text('Benefits', help='One per line.')
    jabjob_founded = fields.Integer('Founded in')
    jabjob_locations = fields.Char('Locations')
    jabjob_linkedin = fields.Char('LinkedIn')
    jabjob_facebook = fields.Char('Facebook')
    jabjob_instagram = fields.Char('Instagram')
    # Employer verification (before the first job goes live)
    jabjob_cr_number = fields.Char('Commercial register number')
    jabjob_verify_email = fields.Char('Company email given for verification')
    jabjob_verify_doc = fields.Binary('Register or licence document', attachment=True)
    jabjob_verify_state = fields.Selection([('pending', 'Waiting for review'), ('rejected', 'Not accepted')],
                                           string='Verification request', index=True)
    jabjob_verify_note = fields.Char('Note to the employer')
    jabjob_verify_date = fields.Datetime('Verification requested on')

    def jabjob_team_role_of(self):
        """owner / recruiter / viewer for this person (owner when nothing is set: older accounts)."""
        self.ensure_one()
        return self.jabjob_team_role or 'owner'

    def jabjob_ensure_slug(self):
        for org in self:
            if org.jabjob_slug:
                continue
            base = _slugify(org.name)
            slug = base
            while self.sudo().search_count([('jabjob_slug', '=', slug), ('id', '!=', org.id)]):
                slug = f'{base}-{secrets.token_hex(2)}'
            org.sudo().jabjob_slug = slug
        return self

    def jabjob_team(self):
        """The people of this company who use JabJob as employers."""
        self.ensure_one()
        return self.sudo().search([('commercial_partner_id', '=', self.id), ('id', '!=', self.id),
                                   ('jabjob_role', '=', 'employer'), ('user_ids', '!=', False)])

    def jabjob_set_verified(self, verified=True):
        """Staff button: verify a company and tell its team on WhatsApp."""
        from ..services import texts
        for org in self.sudo():
            was = org.jabjob_verified
            org.jabjob_verified = verified
            if verified and not was:
                for member in org.jabjob_team():
                    self.env['jabjob.notification'].notify(
                        member, 'verified', texts.text('verified', texts.lang_of(member), company=org.name))

    def jabjob_verification_api(self):
        self.ensure_one()
        required = verification_required(self.env)
        return {'required': required, 'verified': bool(self.jabjob_verified),
                'state': 'verified' if self.jabjob_verified else (self.jabjob_verify_state or 'none'),
                'cr_number': self.jabjob_cr_number or '', 'email': self.jabjob_verify_email or '',
                'note': self.jabjob_verify_note or '', 'has_document': bool(self.jabjob_verify_doc)}

    def action_jabjob_verify(self):
        self.jabjob_set_verified(True)
        self.sudo().write({'jabjob_verify_state': False, 'jabjob_verify_note': False})
        # jobs that were waiting for the verification go live now
        jobs = self.env['hr.job'].sudo().search([('employer_id', 'in', self.ids), ('jabjob_state', '=', 'pending')])
        for job in jobs:
            try:
                job.with_context(jabjob_skip_verify=True).action_jabjob_publish()
            except UserError:
                job.jabjob_state = 'draft'

    def action_jabjob_reject_verification(self):
        """The papers were not accepted. Finished jobs keep waiting, so they go live once new papers pass."""
        self.sudo().write({'jabjob_verify_state': 'rejected'})
        for org in self:
            self.env['jabjob.inbox'].post_employer(org, 'verify_rejected', link='/employer/company', push=True,
                                                   values={'company': org.name})

    def action_jabjob_unverify(self):
        self.jabjob_set_verified(False)


class CompanyPhoto(models.Model):
    _name = 'jabjob.company.photo'
    _description = 'JabJob company page photo'
    _order = 'sequence, id'

    org_id = fields.Many2one('res.partner', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    image = fields.Image(max_width=1600, max_height=1600, required=True)
    caption = fields.Char()

    def to_api(self):
        return [{'id': p.id, 'caption': p.caption or '', 'url': f'/api/jabjob/public/company-photo/{p.id}'}
                for p in self]


class TeamInvite(models.Model):
    _name = 'jabjob.team.invite'
    _description = 'Invitation to a company hiring team'
    _order = 'id desc'

    org_id = fields.Many2one('res.partner', required=True, ondelete='cascade', index=True)
    phone = fields.Char(required=True, index=True)
    name = fields.Char()
    role = fields.Selection([r for r in TEAM_ROLES if r[0] != 'owner'] + [('owner', 'Owner')],
                            default='recruiter', required=True)
    invited_by_id = fields.Many2one('res.users')
    state = fields.Selection([('pending', 'Pending'), ('accepted', 'Accepted'), ('cancelled', 'Cancelled')],
                             default='pending', index=True)

    @api.model
    def pending_for(self, phone):
        phone = normalise_phone(phone)
        return self.sudo().search([('phone', '=', phone), ('state', '=', 'pending')], limit=1)

    @api.model
    def invite(self, org, phone, name, role, user, app_url):
        from ..services import texts
        phone = normalise_phone(phone)
        if not phone:
            raise UserError('Enter a phone number.')
        if role not in ('owner', 'recruiter', 'viewer'):
            raise UserError('Pick a role.')
        existing = self.env['res.users'].sudo().with_context(active_test=False).search([('login', '=', phone)], limit=1)
        if existing and existing.partner_id.commercial_partner_id == org:
            raise UserError('This person is already in your team.')
        if existing and existing.partner_id.jabjob_role == 'candidate':
            raise UserError('This number belongs to a candidate account. Please invite their work number.')
        if existing and existing.partner_id.parent_id and existing.partner_id.jabjob_role == 'employer':
            raise UserError('This number already hires for another company on JabJob.')
        # Each one is a WhatsApp from JabJob's number to someone who may not know us
        if self.sudo().search_count([('org_id', '=', org.id),
                                     ('create_date', '>', fields.Datetime.now() - timedelta(days=1))]) >= INVITES_PER_DAY:
            raise UserError('Too many team invitations today. Please try again tomorrow.')
        self.sudo().search([('phone', '=', phone), ('state', '=', 'pending')]).state = 'cancelled'
        inv = self.sudo().create({'org_id': org.id, 'phone': phone, 'name': name or False, 'role': role,
                                  'invited_by_id': user.id})
        lang = texts.lang_of(existing.partner_id) if existing else texts.lang_of(user.partner_id)
        self.env['jabjob.notification'].sudo().notify(
            existing.partner_id if existing else False, 'team_invite',
            texts.text('team_invite', lang, name=user.partner_id.name, company=org.name,
                       url=app_url.rstrip('/') + '/login?as=employer'),
            phone=phone)
        return inv

    def accept(self, partner):
        """Join the company: the person becomes part of the team with the invited role."""
        self.ensure_one()
        partner.sudo().write({'parent_id': self.org_id.id, 'jabjob_team_role': self.role})
        self.sudo().state = 'accepted'

    def to_api(self):
        return [{'id': i.id, 'phone': i.phone, 'name': i.name or '', 'role': i.role,
                 'date': fields.Datetime.to_string(i.create_date)} for i in self]
