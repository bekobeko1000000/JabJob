"""Growth and trust: invites to apply, referrals, employer reviews, staff broadcasts."""
import secrets

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..services import texts

REVIEW_MIN_SHOWN = 3  # a company's rating is public once it has this many reviews


class ResPartnerGrowth(models.Model):
    _inherit = 'res.partner'

    jabjob_ref_code = fields.Char('Referral code', index=True, copy=False)
    jabjob_referred_by_id = fields.Many2one('res.partner', string='Referred by', index=True, ondelete='set null')
    jabjob_review_ids = fields.One2many('jabjob.employer.review', 'org_id', string='Candidate reviews')

    def jabjob_get_ref_code(self):
        self.ensure_one()
        if not self.jabjob_ref_code:
            self.sudo().jabjob_ref_code = secrets.token_urlsafe(5).replace('-', 'x').replace('_', 'y')
        return self.jabjob_ref_code

    def jabjob_rating_summary(self):
        """Average stars from candidates, shown once there are enough reviews to be fair."""
        self.ensure_one()
        reviews = self.sudo().jabjob_review_ids.filtered(lambda r: not r.hidden)
        if len(reviews) < REVIEW_MIN_SHOWN:
            return None
        return {'average': round(sum(reviews.mapped('stars')) / len(reviews), 1), 'count': len(reviews)}


class JobInvite(models.Model):
    """An employer invited a candidate (found in search or recommended) to apply to a job."""
    _name = 'jabjob.job.invite'
    _description = 'Invitation to apply'
    _order = 'id desc'

    job_id = fields.Many2one('hr.job', required=True, ondelete='cascade', index=True)
    candidate_id = fields.Many2one('jabjob.candidate', required=True, ondelete='cascade', index=True)
    invited_by_id = fields.Many2one('res.users')

    _uniq = models.Constraint('unique(job_id, candidate_id)', 'This candidate was already invited.')

    @api.model
    def invite(self, job, candidate, user, app_url):
        if self.search_count([('job_id', '=', job.id), ('candidate_id', '=', candidate.id)]):
            raise UserError('You already invited this candidate.')
        if not candidate.jabjob_can_be_invited():
            raise UserError('This person is not looking for a job right now.')
        if job.jabjob_state != 'published':
            raise UserError('Publish the job first.')
        rec = self.create({'job_id': job.id, 'candidate_id': candidate.id, 'invited_by_id': user.id})
        partner = candidate.partner_id
        path = f'/j/{job.share_token}'
        self.env['jabjob.notification'].sudo().notify(
            partner, 'invite',
            texts.text('invite', texts.lang_of(partner), employer=texts.text('employer_fallback_cap', texts.lang_of(partner)) if job.confidential
                       else job.employer_id.name, job=job.name,
                       url=app_url.rstrip('/') + path),
            link=path)
        return rec


class EmployerReview(models.Model):
    """A candidate's rating of an employer after an interview or a decision."""
    _name = 'jabjob.employer.review'
    _description = 'Candidate review of an employer'
    _order = 'id desc'

    applicant_id = fields.Many2one('hr.applicant', required=True, ondelete='cascade', index=True)
    org_id = fields.Many2one('res.partner', string='Employer', required=True, index=True, ondelete='cascade')
    job_id = fields.Many2one('hr.job', related='applicant_id.job_id', store=True)
    stars = fields.Integer(required=True)
    comment = fields.Text()
    hidden = fields.Boolean(help='Hidden by JabJob staff (abusive or off-topic).')

    _uniq = models.Constraint('unique(applicant_id)', 'This application was already reviewed.')

    @api.model
    def can_review(self, applicant):
        """After the interview, or once the employer decided after screening."""
        status = applicant.jabjob_status
        if status == 'hired':
            return True
        if status == 'not_selected' and (applicant.answers_date or applicant.round2_invited_date):
            return True
        slot = self.env['jabjob.slot'].sudo().search([('applicant_id', '=', applicant.id)], limit=1)
        return bool(status == 'round2' and slot and slot.start < fields.Datetime.now())

    @api.model
    def submit(self, applicant, stars, comment):
        stars = int(stars or 0)
        if not 1 <= stars <= 5:
            raise UserError('Give 1 to 5 stars.')
        if not self.can_review(applicant):
            raise UserError('You can rate the employer after your interview.')
        existing = self.sudo().search([('applicant_id', '=', applicant.id)], limit=1)
        vals = {'stars': stars, 'comment': (comment or '').strip()[:1000] or False}
        if existing:
            existing.write(vals)
            return existing
        return self.sudo().create(dict(vals, applicant_id=applicant.id,
                                       org_id=applicant.job_id.employer_id.id))


class Broadcast(models.Model):
    """A message from JabJob staff to many users: in the app's bell and as a push, or on WhatsApp."""
    _name = 'jabjob.broadcast'
    _description = 'Broadcast message'
    _order = 'id desc'

    name = fields.Char('Title', required=True)
    audience = fields.Selection([('candidates', 'Candidates'), ('employers', 'Employers'), ('all', 'Everyone')],
                                default='candidates', required=True)
    body_en = fields.Text('Message (English)', required=True)
    body_ar = fields.Text('Message (Arabic)', help='Sent to people who use JabJob in Arabic. Empty = English.')
    link = fields.Char(help='Path in the app opened from the notification, e.g. /jobs')
    whatsapp = fields.Boolean('Also on WhatsApp', help='Costs a message each and goes out slowly (30 a minute).')
    marketing = fields.Boolean('Marketing message', default=True,
                               help='News, tips or offers: sent only to people who agreed to marketing (Egypt PDPL). '
                                    'Untick only for service notices everyone must get, such as a change to the terms.')
    state = fields.Selection([('draft', 'Draft'), ('sending', 'Sending'), ('done', 'Sent')], default='draft')
    last_partner_id = fields.Integer(default=0)
    sent_count = fields.Integer(readonly=True)
    sent_date = fields.Datetime(readonly=True)

    def _domain(self):
        roles = {'candidates': ['candidate'], 'employers': ['employer'], 'all': ['candidate', 'employer']}
        domain = [('jabjob_role', 'in', roles[self.audience]), ('user_ids', '!=', False), ('active', '=', True)]
        if self.marketing:
            domain.append(('jabjob_marketing_ok', '=', True))
        return domain

    def action_send(self):
        for b in self:
            if b.state != 'draft':
                raise UserError('Already sent.')
            b.write({'state': 'sending', 'last_partner_id': 0, 'sent_count': 0})
            b._send_batch(500 if not b.whatsapp else 30)

    def action_count(self):
        self.ensure_one()
        n = self.env['res.partner'].sudo().search_count(self._domain())
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'message': f'{n} people will get this.', 'type': 'info'}}

    def _send_batch(self, size):
        self.ensure_one()
        partners = self.env['res.partner'].sudo().search(
            self._domain() + [('id', '>', self.last_partner_id)], order='id', limit=size)
        Inbox = self.env['jabjob.inbox'].sudo()
        Push = self.env['jabjob.push.device'].sudo()
        for p in partners:
            body = self.body_ar if (p.jabjob_lang == 'ar' and self.body_ar) else self.body_en
            Inbox.post_partner(p, 'broadcast', body, link=self.link or '/inbox', title=self.name)
            Push.notify_partner(p, 'broadcast', body, title=self.name, path=self.link or '/inbox')
            if self.whatsapp and p.phone:
                self.env['jabjob.notification'].sudo().create({
                    'partner_id': p.id, 'phone': p.phone, 'kind': 'broadcast', 'body': body,
                    'channel': 'whatsapp'})._deliver()
        vals = {'sent_count': self.sent_count + len(partners)}
        if partners:
            vals['last_partner_id'] = partners[-1].id
        if len(partners) < size:
            vals.update(state='done', sent_date=fields.Datetime.now())
        self.write(vals)

    @api.model
    def _cron_send(self):
        for b in self.search([('state', '=', 'sending')]):
            b._send_batch(500 if not b.whatsapp else 30)
            self.env.cr.commit()
