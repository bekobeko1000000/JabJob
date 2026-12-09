from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..services import texts

STAGE_XMLIDS = {
    'applied': 'jabjob.stage_applied',
    'shortlisted': 'jabjob.stage_shortlisted',
    'questions': 'jabjob.stage_questions',
    'answered': 'jabjob.stage_answered',
    'round2': 'jabjob.stage_round2',
    'hired': 'jabjob.stage_hired',
}

# What the candidate sees on "My applications" (screen C6).
CANDIDATE_STATUS = [
    ('sent', 'Sent'),
    ('shortlisted', 'Shortlisted'),
    ('answer_questions', 'Answer questions'),
    ('answers_sent', 'Answers sent'),
    ('round2', 'Round 2'),
    ('hired', 'Hired'),
    ('not_selected', 'Not this time'),
    ('withdrawn', 'Withdrawn'),
]


class HrApplicant(models.Model):
    _inherit = 'hr.applicant'

    jabjob_candidate_id = fields.Many2one('jabjob.candidate', string='JabJob candidate', index=True)
    vesume_id = fields.Many2one('jabjob.video', string='Vesume', domain=[('kind', '=', 'vesume')])
    reply_video_ids = fields.One2many('jabjob.video', 'applicant_id', string='Video replies')
    jabjob_origin = fields.Selection([
        ('applied', 'Applied with the job link'),
        ('search', 'Found by the employer in search'),
    ], default='applied')
    match_score = fields.Integer(help='How well tags match the job filters, 0-100. Used for ranking only.')
    swipe = fields.Selection([('right', 'Shortlisted'), ('left', 'Rejected')], index=True)
    swipe_date = fields.Datetime()
    questions_sent_date = fields.Datetime()
    questions_deadline = fields.Datetime()
    answers_date = fields.Datetime()
    employer_rating = fields.Integer('Employer rating (1-5)')
    employer_notes = fields.Text()
    scorecard_ids = fields.One2many('jabjob.scorecard', 'applicant_id', string='Team scorecards')
    jabjob_label_ids = fields.Many2many('jabjob.label', 'hr_applicant_jabjob_label_rel', string='Labels')
    withdrawn_date = fields.Datetime(help='The candidate withdrew this application.')
    not_selected_reason = fields.Selection([
        ('position_filled', 'Position filled'),
        ('experience', 'Needs more experience'),
        ('language', 'Language level'),
        ('location', 'Too far from the workplace'),
        ('availability', 'Availability or shifts'),
        ('pay', 'Pay expectations'),
        ('communication', 'Communication in the videos'),
        ('no_answer', 'Did not answer the questions in time'),
        ('other', 'Other'),
    ], help='Shown to the candidate with "Not this time".')
    round2_invited_date = fields.Datetime()
    hired_date = fields.Datetime(index=True)
    viewed_date = fields.Datetime('First seen by the employer')
    jabjob_chat_blocked_by = fields.Selection(
        [('candidate', 'Candidate'), ('employer', 'Employer')], string='Chat blocked by',
        help='Either side can block the conversation: no more messages until the same side unblocks it.')
    jabjob_status = fields.Selection(CANDIDATE_STATUS, compute='_compute_jabjob_status',
                                     string='Candidate status')

    @api.model
    def _jj_stage(self, key):
        return self.env.ref(STAGE_XMLIDS[key])

    @api.depends('stage_id', 'active', 'refuse_reason_id', 'swipe', 'answers_date', 'withdrawn_date')
    def _compute_jabjob_status(self):
        refs = {key: self.env.ref(xmlid, raise_if_not_found=False) for key, xmlid in STAGE_XMLIDS.items()}
        by_stage = {stage.id: key for key, stage in refs.items() if stage}
        for app in self:
            if app.withdrawn_date:
                app.jabjob_status = 'withdrawn'
                continue
            if app.refuse_reason_id or not app.active:
                app.jabjob_status = 'not_selected'
                continue
            key = by_stage.get(app.stage_id.id)
            app.jabjob_status = {
                'shortlisted': 'shortlisted',
                'questions': 'answer_questions',
                'answered': 'answers_sent',
                'round2': 'round2',
                'hired': 'hired',
            }.get(key, 'sent')

    # ------------------------------------------------------------------
    # Hiring flow. Each step is a plain Odoo stage move, so bulk actions
    # (mass hiring) are just these methods on a larger recordset.
    # ------------------------------------------------------------------
    def _jj_refuse(self, reason_xmlid='hr_recruitment.refuse_reason_1', reason_key=None):
        reason = self.env.ref(reason_xmlid, raise_if_not_found=False)
        vals = {
            'refuse_reason_id': reason.id if reason else False,
            'refuse_date': fields.Datetime.now(),
            'active': False,
        }
        if reason_key in dict(self._fields['not_selected_reason'].selection):
            vals['not_selected_reason'] = reason_key
        self.write(vals)
        for app in self:
            self.env['jabjob.notification'].notify(
                app.partner_id, 'not_selected',
                texts.text('not_selected', texts.lang_of(app.partner_id), job=app.job_id.name),
                applicant=app)

    def jabjob_shortlist(self):
        """Shortlist, and tell the candidate (once)."""
        for app in self:
            first = app.swipe != 'right'
            app.write({'stage_id': self._jj_stage('shortlisted').id, 'swipe': 'right',
                       'swipe_date': fields.Datetime.now()})
            if first:
                lang = texts.lang_of(app.partner_id)
                self.env['jabjob.notification'].notify(
                    app.partner_id, 'shortlisted',
                    texts.text('shortlisted', lang, job=app.job_id.name,
                               employer=app.job_id.employer_id.name or texts.text('employer_fallback_cap', lang)),
                    applicant=app)

    def jabjob_reject(self, reason=None):
        self.write({'swipe': 'left', 'swipe_date': fields.Datetime.now()})
        self._jj_refuse(reason_key=reason)

    def jabjob_send_questions(self, hours=None):
        """Send the job's video questions. ``hours``: how long the candidate has to answer
        (2 = "answer now" screening; default the job's setting, 72)."""
        now = fields.Datetime.now()
        for app in self:
            if not app.active:
                raise UserError(f'{app.partner_name} is no longer in the running.')
            if not app.job_id.question_ids:
                raise UserError('Add questions to the job first.')
            hours = int(hours or app.job_id.reply_deadline_hours or 72)
            app.write({
                'stage_id': self._jj_stage('questions').id,
                'questions_sent_date': now,
                'questions_deadline': now + timedelta(hours=hours),
            })
            lang = texts.lang_of(app.partner_id)
            self.env['jabjob.notification'].notify(
                app.partner_id, 'questions',
                texts.text('questions', lang, job=app.job_id.name, count=len(app.job_id.question_ids),
                           hours=hours, employer=app.job_id.employer_id.name
                           or texts.text('employer_fallback', lang)),
                applicant=app)

    def jabjob_missing_questions(self):
        self.ensure_one()
        answered = self.reply_video_ids.filtered(
            lambda v: v.state in ('uploaded', 'published') and v.sent_date).question_id
        return self.job_id.question_ids - answered

    def jabjob_submit_replies(self):
        for app in self:
            pending = app.reply_video_ids.filtered(lambda v: v.state == 'uploaded' and not v.sent_date)
            pending.write({'sent_date': fields.Datetime.now()})
            if app.jabjob_missing_questions():
                raise UserError('Please answer every question before sending.')
            app.write({'stage_id': self._jj_stage('answered').id, 'answers_date': fields.Datetime.now()})
            if app.job_id.employer_id:
                self.env['jabjob.inbox'].post_employer(
                    app.job_id.employer_id, 'answers_in', link=f'/employer/jobs/{app.job_id.id}/shortlist',
                    applicant=app, push=True, values={'name': app.partner_name, 'job': app.job_id.name})

    def jabjob_rate(self, rating=None, notes=None):
        vals = {}
        if rating is not None:
            rating = int(rating)
            if not 1 <= rating <= 5:
                raise UserError('Rating must be between 1 and 5.')
            vals['employer_rating'] = rating
            vals['priority'] = str(min(3, max(0, rating - 2)))
        if notes is not None:
            vals['employer_notes'] = notes
        self.write(vals)

    def jabjob_invite_round2(self):
        for app in self:
            if not app.active:
                raise UserError(f'{app.partner_name} is no longer in the running.')
            app.write({'stage_id': self._jj_stage('round2').id,
                       'round2_invited_date': fields.Datetime.now()})
            self.env['jabjob.notification'].notify(
                app.partner_id, 'round2',
                texts.text('round2', texts.lang_of(app.partner_id), job=app.job_id.name), applicant=app)

    def jabjob_book_slot(self, slot):
        self.ensure_one()
        if slot.job_id != self.job_id:
            raise UserError('This slot belongs to another job.')
        if slot.applicant_id and slot.applicant_id != self:
            raise UserError('This slot was just taken. Please pick another one.')
        if self.jabjob_status != 'round2':
            raise UserError('You can book a slot once you are invited to round 2.')
        # free any slot this applicant held before
        self.env['jabjob.slot'].search([('applicant_id', '=', self.id), ('id', '!=', slot.id)]).release()
        slot.book(self)
        return slot

    def jabjob_withdraw(self):
        """The candidate pulls out: the employer team is told, a booked interview slot is freed."""
        for app in self:
            if app.jabjob_status in ('hired', 'not_selected', 'withdrawn'):
                raise UserError('This application is already closed.')
            self.env['jabjob.slot'].sudo().search([('applicant_id', '=', app.id)]).write({'applicant_id': False})
            app.write({'withdrawn_date': fields.Datetime.now(), 'active': False})
            if app.job_id.employer_id:
                self.env['jabjob.inbox'].post_employer(
                    app.job_id.employer_id, 'withdrawn', link=f'/employer/jobs/{app.job_id.id}/pipeline',
                    applicant=app, values={'name': app.partner_name or '', 'job': app.job_id.name})

    def jabjob_decide(self, hired, reason=None):
        for app in self:
            if hired:
                app.write({'stage_id': self._jj_stage('hired').id, 'hired_date': fields.Datetime.now()})
                self.env['jabjob.notification'].notify(
                    app.partner_id, 'hired',
                    texts.text('hired', texts.lang_of(app.partner_id), job=app.job_id.name),
                    applicant=app)
            else:
                app._jj_refuse(reason_key=reason)

    # ------------------------------------------------------------------
    def to_api_employer(self):
        self.ensure_one()
        cand = self.jabjob_candidate_id
        return {
            'id': self.id,
            'candidate': cand and self.env['jabjob.candidate'].card_for_employer(cand, self.job_id) or None,
            'stage': self.stage_id.name,
            'status': self.jabjob_status,
            'origin': self.jabjob_origin,
            'match_score': self.match_score,
            'rating': self.employer_rating,
            'notes': self.employer_notes,
            'questions_deadline': fields.Datetime.to_string(self.questions_deadline) if self.questions_deadline else None,
            'replies': [v.to_api() for v in self.reply_video_ids.filtered(
                lambda v: v.sent_date and v.state != 'deleted').sorted(lambda v: v.question_id.sequence)],
            'slot': self._jj_slot_api(),
            'scorecards': self.scorecard_ids.to_api(),
            'score_summary': self.env['jabjob.scorecard'].summary(self.scorecard_ids),
            'labels': self.jabjob_label_ids.to_api(),
            'withdrawn': bool(self.withdrawn_date),
            'not_selected_reason': self.not_selected_reason or None,
        }

    def to_api_candidate(self):
        self.ensure_one()
        job = self.job_id
        replies = self.reply_video_ids.filtered(lambda v: v.state != 'deleted')
        questions = []
        if self.jabjob_status in ('answer_questions', 'answers_sent', 'round2', 'hired'):
            for q in job.question_ids:
                answer = replies.filtered(lambda v: v.question_id == q).sorted('create_date', reverse=True)[:1]
                questions.append({'id': q.id, 'text': q.text, 'max_seconds': q.max_seconds,
                                  'answer': answer.to_api(for_candidate=True) if answer else None})
        slots = []
        if self.jabjob_status == 'round2':
            slots = [s.to_api() for s in job.slot_ids.filtered(
                lambda s: (not s.applicant_id or s.applicant_id == self) and s.start > fields.Datetime.now())]
        return {
            'id': self.id,
            'job': {'id': job.id, 'title': job.name, 'employer': job.employer_id.name,
                    'area': job.area_id.display_name or None},
            'status': self.jabjob_status,
            'applied': fields.Datetime.to_string(self.create_date),
            'viewed': fields.Datetime.to_string(self.viewed_date) if self.viewed_date else None,
            'not_selected_reason': self.not_selected_reason or None,
            'can_withdraw': self.jabjob_status not in ('hired', 'not_selected', 'withdrawn'),
            'questions_deadline': fields.Datetime.to_string(self.questions_deadline) if self.questions_deadline else None,
            'questions': questions,
            'slots': slots,
            'booked_slot': self._jj_slot_api(),
            'timeline': self._jj_timeline(),
            'can_chat': self.env['jabjob.message'].can_chat(self),
            'employer_photo': f'/api/jabjob/public/photo/{job.employer_id.id}' if job.employer_id.image_128 else None,
            'employer_verified': bool(job.employer_id.jabjob_verified),
            'job_token': job.share_token,
            'can_review': self.env['jabjob.employer.review'].sudo().can_review(self),
            'my_review': self._jj_my_review(),
        }

    def _jj_my_review(self):
        review = self.env['jabjob.employer.review'].sudo().search([('applicant_id', '=', self.id)], limit=1)
        return {'stars': review.stars, 'comment': review.comment or ''} if review else None

    def _jj_timeline(self):
        """The steps of this application for the candidate's timeline, with dates."""
        self.ensure_one()
        ts = lambda d: fields.Datetime.to_string(d) if d else None
        status = self.jabjob_status
        slot = self.env['jabjob.slot'].sudo().search([('applicant_id', '=', self.id)], limit=1)
        rank = ['sent', 'shortlisted', 'answer_questions', 'answers_sent', 'round2', 'hired']
        reached = rank.index(status) if status in rank else -1
        steps = [
            ('applied', self.create_date, True),
            ('viewed', self.viewed_date or self.swipe_date, bool(self.viewed_date or self.swipe_date) or reached >= 1),
            ('shortlisted', self.swipe_date if self.swipe == 'right' else None, reached >= 1),
            ('questions', self.questions_sent_date, reached >= 2),
            ('answers', self.answers_date, reached >= 3),
            ('interview', slot.start if slot else self.round2_invited_date, reached >= 4),
            ('hired', self.hired_date, status == 'hired'),
        ]
        if not self.job_id.question_ids and not self.questions_sent_date:
            steps = [st for st in steps if st[0] not in ('questions', 'answers')]
        # The hint under the current step says what is happening now, from the status.
        hint = {'sent': 'applied', 'shortlisted': 'shortlisted', 'answer_questions': 'questions',
                'answers_sent': 'answers', 'round2': 'interview'}.get(status)
        out, current_set = [], False
        for key, date, done in steps:
            state = 'done' if done else 'todo'
            item = {'key': key, 'date': ts(date), 'state': state}
            if not done and not current_set and status not in ('not_selected', 'withdrawn'):
                item.update(state='current', hint=hint)
                current_set = True
            out.append(item)
        if status in ('not_selected', 'withdrawn'):
            out = [st for st in out if st['state'] == 'done']
            out.append({'key': status, 'date': ts(self.withdrawn_date or self.refuse_date), 'state': 'stopped',
                        'reason': self.not_selected_reason or None})
        return out

    def _jj_slot_api(self):
        slot = self.env['jabjob.slot'].sudo().search([('applicant_id', '=', self.id)], limit=1)
        return slot.to_api() if slot else None
