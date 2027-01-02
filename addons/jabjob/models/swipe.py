from odoo import api, fields, models
from odoo.exceptions import UserError

from ..services import matching, texts


class JabjobSwipe(models.Model):
    """One swipe on the deck. Kept so the last swipe can be undone and so a
    candidate is not shown twice for the same job."""
    _name = 'jabjob.swipe'
    _description = 'Swipe decision'
    _order = 'id desc'

    job_id = fields.Many2one('hr.job', required=True, ondelete='cascade', index=True)
    candidate_id = fields.Many2one('jabjob.candidate', required=True, ondelete='cascade', index=True)
    applicant_id = fields.Many2one('hr.applicant', ondelete='set null')
    user_id = fields.Many2one('res.users', required=True, default=lambda s: s.env.user)
    direction = fields.Selection([('right', 'Right: shortlist'), ('left', 'Left: reject'),
                                  ('invite', 'Star: invited to apply')], required=True)
    invite_id = fields.Many2one('jabjob.job.invite', ondelete='set null')
    prev_stage_id = fields.Many2one('hr.recruitment.stage')
    prev_active = fields.Boolean()
    created_applicant = fields.Boolean()
    undone = fields.Boolean()
    used_bonus = fields.Boolean('Paid with an extra shortlist', help='Earned with a referral: not counted in the plan.')

    @api.model
    def do_swipe(self, job, candidate, direction, user):
        if direction not in ('right', 'left', 'invite'):
            raise UserError('Swipe right or left.')
        Applicant = self.env['hr.applicant'].with_context(active_test=False)
        applicant = Applicant.search([('job_id', '=', job.id), ('jabjob_candidate_id', '=', candidate.id)], limit=1)
        # A closed job takes no new people, but those who applied in time can still be reviewed
        if job.jabjob_state != 'published' and not (job.jabjob_state == 'closed' and applicant):
            raise UserError('Publish the job before reviewing candidates.')
        last = self.search([('job_id', '=', job.id), ('candidate_id', '=', candidate.id), ('undone', '=', False)],
                           limit=1)
        if last.direction == direction and (
                (direction == 'right' and applicant.swipe == 'right' and applicant.active)
                or (direction == 'left' and not applicant.active)
                or (direction == 'invite' and last.invite_id)):
            return last, applicant  # a double tap: one decision, one undo
        vals = {'job_id': job.id, 'candidate_id': candidate.id, 'user_id': user.id, 'direction': direction}
        if applicant:
            vals.update(applicant_id=applicant.id, prev_stage_id=applicant.stage_id.id,
                        prev_active=applicant.active)
        if direction == 'invite' and applicant:
            direction = vals['direction'] = 'right'  # already applied: a star is a shortlist
        if direction in ('right', 'invite') and not applicant and not candidate.jabjob_can_be_invited():
            raise UserError('This person is not looking for a job right now.')
        if direction == 'invite':
            vals['invite_id'] = self.env['jabjob.job.invite'].star(job, candidate, user).id
        elif direction == 'right':
            if not applicant:
                # Shortlisting someone who did not apply uses one of the plan's shortlists
                vals['used_bonus'] = self.env['jabjob.subscription'].check_quota(job.employer_id, 'unlock') == 'bonus'
                applicant = self.env['jabjob.candidate'].create_application(
                    candidate, job, origin='search', stage_key='shortlisted')
                vals.update(applicant_id=applicant.id, created_applicant=True)
            applicant.jabjob_shortlist()
        elif applicant and applicant.active:
            applicant.with_context(jabjob_delay_reject=True).jabjob_reject()
        swipe = self.create(vals)
        return swipe, applicant

    @api.model
    def undo_last(self, job, user):
        swipe = self.search([('job_id', '=', job.id), ('user_id', '=', user.id), ('undone', '=', False)],
                            limit=1)
        if not swipe:
            raise UserError('Nothing to undo.')
        app = swipe.applicant_id.with_context(active_test=False)
        if app:
            before_next_step = {'right': ('shortlisted', 'answers_sent'), 'left': ('not_selected',)}
            if app.jabjob_status not in before_next_step.get(swipe.direction, ()):
                raise UserError(f'{app.partner_name} has already moved on, so this swipe cannot be undone.')
            if app.round2_invited_date or app.offer_date:
                # The phone number was shown: giving the unlock back would make it free
                raise UserError(f'{app.partner_name} has already moved on, so this swipe cannot be undone.')
        if swipe.invite_id:
            swipe.invite_id.filtered(lambda i: i.state == 'open').unlink()
        if swipe.created_applicant and app:
            app.unlink()
            if swipe.used_bonus:
                job.employer_id.sudo().jabjob_bonus_unlocks += 1
        elif app:
            app.write({
                'stage_id': swipe.prev_stage_id.id or app.stage_id.id,
                'active': swipe.prev_active,
                'swipe': False,
                'refuse_reason_id': False if swipe.prev_active else app.refuse_reason_id.id,
                'refuse_date': False if swipe.prev_active else app.refuse_date,
                'not_selected_reason': False if swipe.prev_active else app.not_selected_reason,
                'reject_notify_at': False,
            })
        swipe.undone = True
        return swipe

    @api.model
    def deck(self, job, filters=None, limit=20):
        """Candidates to swipe for a job: people who applied plus matching
        Vesumes from the talent pool, best match first."""
        swiped = self.search([('job_id', '=', job.id), ('undone', '=', False)]).candidate_id
        Candidate = self.env['jabjob.candidate']
        pool = Candidate.search([
            ('id', 'not in', swiped.ids),
            ('active', '=', True),
            ('job_status', '!=', 'not_looking'),
            ('video_ids.kind', '=', 'vesume'),
            ('video_ids.state', '=', 'published'),
        ])
        applied = self.env['hr.applicant'].search([
            ('job_id', '=', job.id), ('jabjob_candidate_id', 'not in', swiped.ids),
        ])
        # Screening link: hidden until the answers are in, then shown whatever the job's filters say.
        # The employer picked these people, and they often have no languages or area on their profile yet.
        unfinished = applied.filtered(
            lambda a: a.jabjob_screening_open() and not a.jabjob_screening_later).jabjob_candidate_id
        screened = applied.filtered(lambda a: a.jabjob_screening and a.answers_date).jabjob_candidate_id
        applied = applied.jabjob_candidate_id
        if job.jabjob_state != 'published':
            pool = Candidate.browse()  # closed: only the people who applied in time
        from .talent import talent_filter_domain
        extra = talent_filter_domain((filters or {}).get('extra') or {})
        people = (pool | applied) - unfinished
        if extra:
            people = Candidate.with_context(active_test=False).search(extra + [('id', 'in', people.ids)])
        filters = matching.normalise_filters(job, filters or {})
        # People who applied are always shown, unless the employer changed a filter by hand
        chosen = matching.chosen_filters(job, filters)
        rows = []
        for cand in people:
            if cand not in screened and not matching.passes_filters(
                    cand, job, chosen if cand in applied else filters):
                continue
            score, reasons = matching.score(cand, job)
            rows.append((cand in applied, score, cand, reasons))
        # people who applied first, then featured candidates, then best match
        rows.sort(key=lambda r: (not r[0], not r[2].jabjob_is_featured(), -r[1], -r[2].id))
        total = len(rows)
        return total, [(cand, score, reasons, has_applied) for has_applied, score, cand, reasons in rows[:limit]]
