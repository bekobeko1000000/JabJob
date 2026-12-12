"""Swipe-app moments (Tinder layout gaps, Dec 2026): employer "invite to apply" stars,
candidate "super apply", and the "it's a match" moment on both sides."""
import os
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError


INVITES_PER_JOB_DAY = 30
SUPER_APPLIES_PER_DAY = 1
MATCH_STATUSES = ('shortlisted', 'answer_questions', 'answers_sent', 'round2', 'offer', 'hired')


class JabjobJobInvite(models.Model):
    """Invitations to apply (models/growth.py) gain an answer, so they can be a star on the deck
    and an "Interested in you" item with one-tap apply."""
    _inherit = 'jabjob.job.invite'

    employer_id = fields.Many2one(related='job_id.employer_id', store=True, index=True)
    state = fields.Selection([('open', 'Waiting'), ('applied', 'Applied'), ('declined', 'Declined')],
                             default='open', required=True, index=True)
    applicant_id = fields.Many2one('hr.applicant', ondelete='set null')
    answer_date = fields.Datetime()

    @api.model
    def star(self, job, candidate, user):
        """A star on the deck: invite someone from the talent pool without using an unlock."""
        existing = self.search([('job_id', '=', job.id), ('candidate_id', '=', candidate.id)], limit=1)
        if existing:
            return existing
        since = fields.Datetime.now() - timedelta(days=1)
        if self.search_count([('job_id', '=', job.id), ('create_date', '>=', since)]) >= INVITES_PER_JOB_DAY:
            raise UserError(f'You can invite up to {INVITES_PER_JOB_DAY} people a day for one job.')
        base = os.environ.get('JABJOB_APP_ORIGIN') or self.env['ir.config_parameter'].sudo().get_param(
            'web.base.url') or ''
        return self.invite(job, candidate, user, base)

    def answer(self, accept):
        """Candidate answers: apply (and match straight away, since both sides said yes) or decline."""
        self.ensure_one()
        if self.state != 'open':
            raise UserError('You already answered this invitation.')
        if not accept:
            self.write({'state': 'declined', 'answer_date': fields.Datetime.now()})
            return self.env['hr.applicant']
        job = self.job_id
        if job.jabjob_state != 'published':
            raise UserError('This job is closed.')
        cand = self.candidate_id
        vesume = cand.vesume_for_role(job.jabjob_role_id)
        if not vesume:
            raise UserError('Record and publish a Vesume first.')
        app = self.env['jabjob.candidate'].create_application(cand, job, vesume=vesume)
        if not app.active:
            raise UserError('You already applied to this job.')
        app.with_context(jabjob_quiet_shortlist=True).jabjob_shortlist()  # both said yes: a match
        self.write({'state': 'applied', 'applicant_id': app.id, 'answer_date': fields.Datetime.now()})
        if job.employer_id:
            self.env['jabjob.inbox'].post_employer(
                job.employer_id, 'invite_accepted', link=f'/employer/jobs/{job.id}/shortlist', applicant=app,
                push=True, values={'name': cand.name, 'job': job.name})
        return app

    def to_api(self):
        out = []
        for inv in self:
            job, org = inv.job_id, inv.job_id.employer_id
            hidden = job.confidential
            out.append({
                'id': inv.id, 'state': inv.state, 'date': fields.Datetime.to_string(inv.create_date),
                'job': {'id': job.id, 'title': job.name, 'token': job.share_token,
                        'open': job.jabjob_state == 'published', 'area': job.area_id.display_name or None},
                'employer': None if hidden else org.name,
                'employer_photo': None if hidden or not org.image_128 else f'/api/jabjob/public/photo/{org.id}',
                'verified': bool(org.jabjob_verified) and not hidden,
                'applicant_id': inv.applicant_id.id or None,
            })
        return out


class HrApplicantTinder(models.Model):
    _inherit = 'hr.applicant'

    jabjob_super = fields.Boolean('Super apply', help='The candidate starred this job when applying.')
    jabjob_match_seen = fields.Boolean(help='The candidate has seen the "it\'s a match" screen.')

    def jabjob_is_match(self):
        self.ensure_one()
        return self.active and self.jabjob_status in MATCH_STATUSES


class JabjobCandidateTinder(models.Model):
    _inherit = 'jabjob.candidate'

    def super_applies_left(self):
        self.ensure_one()
        since = fields.Datetime.now() - timedelta(days=1)
        used = self.env['hr.applicant'].sudo().with_context(active_test=False).search_count(
            [('jabjob_candidate_id', '=', self.id), ('jabjob_super', '=', True), ('create_date', '>=', since)])
        return max(0, SUPER_APPLIES_PER_DAY - used)

    def unseen_matches(self):
        self.ensure_one()
        apps = self.env['hr.applicant'].sudo().search(
            [('jabjob_candidate_id', '=', self.id), ('jabjob_match_seen', '=', False), ('swipe', '=', 'right')])
        return apps.filtered(lambda a: a.jabjob_is_match())
