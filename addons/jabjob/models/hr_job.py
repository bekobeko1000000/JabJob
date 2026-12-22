import secrets

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import html2plaintext, plaintext2html

from .catalog import (AVAILABILITY, CAREER_LEVEL, EDUCATION_LEVEL, EXPERIENCE, GENDER, LANGUAGE_LEVELS,
                      PAY_PERIOD, WORKPLACE)


class HrJob(models.Model):
    _inherit = 'hr.job'

    jabjob_state = fields.Selection([
        ('draft', 'Being described'),
        ('pending', 'Waiting for company verification'),
        ('published', 'Open'),
        ('closed', 'Closed'),
    ], default='draft', index=True, string='JabJob status')
    is_jabjob = fields.Boolean(index=True)
    employer_id = fields.Many2one('res.partner', string='Employer', index=True,
                                  domain=[('is_company', '=', True)])
    employer_user_id = fields.Many2one('res.users', string='Created by (employer)')
    jabjob_role_id = fields.Many2one('jabjob.role', string='Role template')
    jabjob_skill_ids = fields.Many2many('jabjob.skill', 'hr_job_jabjob_skill_rel', string='Skills wanted')
    language_req_ids = fields.One2many('jabjob.job.language', 'job_id', string='Languages wanted')
    area_id = fields.Many2one('jabjob.area', string='Area')
    radius_km = fields.Integer(default=15)
    availability = fields.Selection(AVAILABILITY)
    min_experience = fields.Selection(EXPERIENCE)
    start_by = fields.Date('Start by')
    headcount = fields.Integer(default=1)
    pay_min = fields.Float()
    pay_max = fields.Float()
    pay_period = fields.Selection(PAY_PERIOD, default='month')
    pay_currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    shift_notes = fields.Char('Shifts / schedule')
    vesume_prompt = fields.Text('Vesume prompt', help='What candidates are asked to talk about.')
    question_ids = fields.One2many('jabjob.job.question', 'job_id', string='Video reply questions')
    reply_deadline_hours = fields.Integer(default=72)

    # Richer job card (Wuzzuf-level data), all optional
    category_id = fields.Many2one('jabjob.category', string='Category', index=True)
    career_level = fields.Selection(CAREER_LEVEL)
    education_level = fields.Selection(EDUCATION_LEVEL, string='Minimum education')
    workplace = fields.Selection(WORKPLACE, default='onsite')
    years_min = fields.Integer('Years of experience from')
    years_max = fields.Integer('Years of experience to')
    benefits = fields.Text(help='One benefit per line, e.g. "Medical insurance".')
    requirements = fields.Text(help='One requirement per line.')
    hide_pay = fields.Boolean('Hide pay from candidates')
    confidential = fields.Boolean(help='Hide the company name and logo on the job.')
    close_date = fields.Date('Applications close on', help='The job closes by itself after this day.')
    job_video_id = fields.Many2one('jabjob.video', string='Job video', ondelete='set null',
                                   help='The hiring manager presents the job (30 to 60 seconds).')

    # Casting guardrail
    is_casting = fields.Boolean(related='jabjob_role_id.is_casting', store=True)
    casting_approved = fields.Boolean(
        tracking=True, help='Set by JabJob staff. Gender, age and look filters work only once approved.')
    casting_gender = fields.Selection(GENDER)
    casting_age_min = fields.Integer('Playing age from')
    casting_age_max = fields.Integer('Playing age to')

    share_token = fields.Char(default=lambda s: secrets.token_urlsafe(9), copy=False, index=True)
    screen_token = fields.Char('Screening link token', copy=False, index=True,
                               help='Second link of the job: the Vesume and the video questions in one sitting.')
    description_auto = fields.Text(help='The description as JabJob last wrote it. While the description still says '
                                        'this, the job chat may refresh it; an employer\'s own text is never replaced.')
    chat_message_ids = fields.One2many('jabjob.chat.message', 'job_id', string='Job chat')
    slot_ids = fields.One2many('jabjob.slot', 'job_id', string='Round 2 slots')
    jabjob_published_date = fields.Datetime('First published', copy=False, index=True)
    swipe_ids = fields.One2many('jabjob.swipe', 'job_id', string='Swipes')

    _share_token_uniq = models.Constraint('unique(share_token)', 'Share link must be unique.')
    _screen_token_uniq = models.Constraint('unique(screen_token)', 'Screening link must be unique.')

    def jabjob_ensure_screen_token(self):
        for job in self.filtered(lambda j: not j.screen_token):
            job.screen_token = secrets.token_urlsafe(9)
        return self[:1].screen_token

    @api.model
    def jabjob_by_token(self, token):
        """The job behind a /j/<token> link, and whether it is the screening link."""
        token = str(token or '')
        if not token:
            return self.browse(), False
        job = self.search([('share_token', '=', token)], limit=1)
        if job:
            return job, False
        job = self.search([('screen_token', '=', token)], limit=1)
        return job, bool(job.question_ids)

    @staticmethod
    def _plain(html):
        return ' '.join(html2plaintext(html or '').split())

    def jabjob_set_description(self, text):
        """Save a description JabJob wrote, unless the employer has written their own."""
        self.ensure_one()
        text = (text or '').strip()[:4000]
        current = self._plain(self.description)
        if not text or (current and current != self._plain(self.description_auto)):
            return False
        html = plaintext2html(text)
        self.write({'description': html, 'description_auto': html})
        return True

    def jabjob_write_description(self, use_ai=True):
        from ..services import ai
        for job in self:
            job.jabjob_set_description(ai.write_description(self.env, job, use_ai=use_ai))

    def casting_filters_active(self):
        self.ensure_one()
        return bool(self.is_casting and self.casting_approved)

    def action_jabjob_publish(self):
        for job in self:
            if not job.jabjob_role_id and not job.category_id:
                raise UserError('Pick a role or a category before publishing.')
            if not job.question_ids:
                raise UserError('Add at least one video reply question.')
            from .team import verification_required
            org = job.employer_id
            if org and not org.jabjob_verified and verification_required(self.env) \
                    and not self.env.context.get('jabjob_skip_verify') and not job.jabjob_published_date:
                if not org.jabjob_verify_state == 'pending':
                    raise UserError('Verify your company first: send your commercial register number '
                                    'from the Company tab. Your job goes live as soon as we check it.')
                job.jabjob_state = 'pending'
                continue
            if not job._plain(job.description):
                job.jabjob_write_description()
            vals = {'jabjob_state': 'published'}
            if 'is_published' in job._fields:
                vals['is_published'] = True
            if not job.jabjob_published_date:
                # Opening a new job uses one of the plan's jobs (re-opening a closed one does not)
                self.env['jabjob.subscription'].check_quota(job.employer_id, 'job')
                vals['jabjob_published_date'] = fields.Datetime.now()
            first = not job.jabjob_published_date
            job.write(vals)
            if first:
                self.env['jabjob.follow'].notify_new_job(job)

    def action_jabjob_close(self):
        self.write({'jabjob_state': 'closed'})

    @api.model
    def _cron_close_expired(self):
        """Close open jobs whose closing date has passed."""
        self.sudo().search([('is_jabjob', '=', True), ('jabjob_state', '=', 'published'),
                            ('close_date', '!=', False),
                            ('close_date', '<', fields.Date.context_today(self))]).action_jabjob_close()

    def applicant_count_public(self):
        """How many people applied (shown as "Be the first" / "Few applicants")."""
        self.ensure_one()
        return self.env['hr.applicant'].sudo().with_context(active_test=False).search_count(
            [('job_id', '=', self.id), ('jabjob_origin', '=', 'applied')])

    def action_approve_casting(self):
        self.write({'casting_approved': True})

    def to_api(self, detail=False):
        self.ensure_one()
        data = {
            'id': self.id,
            'title': self.name,
            'state': self.jabjob_state,
            'employer': self.employer_id.name,
            'confidential': self.confidential,
            'category': self.category_id and {'id': self.category_id.id, 'name': self.category_id.name} or None,
            'career_level': self.career_level or None,
            'education_level': self.education_level or None,
            'workplace': self.workplace or 'onsite',
            'years_min': self.years_min or None,
            'years_max': self.years_max or None,
            'benefits': [b.strip() for b in (self.benefits or '').splitlines() if b.strip()],
            'requirements': [b.strip() for b in (self.requirements or '').splitlines() if b.strip()],
            'hide_pay': self.hide_pay,
            'close_date': fields.Date.to_string(self.close_date) if self.close_date else None,
            'posted': fields.Datetime.to_string(self.jabjob_published_date) if self.jabjob_published_date else None,
            'job_video': self.job_video_id.to_api() if self.job_video_id and self.job_video_id.state in (
                'uploaded', 'published') else None,
            'role': self.jabjob_role_id and {'id': self.jabjob_role_id.id, 'name': self.jabjob_role_id.name,
                                             'is_casting': self.jabjob_role_id.is_casting} or None,
            'skills': [{'id': s.id, 'name': s.name} for s in self.jabjob_skill_ids],
            'languages': [{'id': l.language_id.id, 'name': l.language_id.name, 'code': l.language_id.code,
                           'min_level': l.min_level} for l in self.language_req_ids],
            'area': self.area_id and {'id': self.area_id.id, 'name': self.area_id.display_name} or None,
            'radius_km': self.radius_km,
            'availability': self.availability,
            'min_experience': self.min_experience,
            'start_by': fields.Date.to_string(self.start_by) if self.start_by else None,
            'headcount': self.headcount,
            'pay': {'min': self.pay_min, 'max': self.pay_max, 'period': self.pay_period,
                    'currency': self.pay_currency_id.name},
            'shift_notes': self.shift_notes,
            'vesume_prompt': self.vesume_prompt,
            'share_token': self.share_token,
            'description': self.description and str(self.description) or '',
        }
        if detail:
            data['questions'] = [{'id': q.id, 'text': q.text, 'max_seconds': q.max_seconds}
                                 for q in self.question_ids]
            data['is_casting'] = self.is_casting
            data['casting_approved'] = self.casting_approved
            data['casting'] = {'gender': self.casting_gender, 'age_min': self.casting_age_min,
                               'age_max': self.casting_age_max}
            data['reply_deadline_hours'] = self.reply_deadline_hours
        return data


class JabjobJobLanguage(models.Model):
    _name = 'jabjob.job.language'
    _description = 'Language required by a job'

    job_id = fields.Many2one('hr.job', required=True, ondelete='cascade')
    language_id = fields.Many2one('jabjob.language', required=True)
    min_level = fields.Selection(LANGUAGE_LEVELS, required=True, default='conversational')


class JabjobJobQuestion(models.Model):
    _name = 'jabjob.job.question'
    _description = 'Video reply question'
    _order = 'sequence, id'

    job_id = fields.Many2one('hr.job', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    text = fields.Text(required=True)
    max_seconds = fields.Integer(default=90)


class JabjobChatMessage(models.Model):
    """History of the conversational job creation."""
    _name = 'jabjob.chat.message'
    _description = 'Job chat message'
    _order = 'id'

    job_id = fields.Many2one('hr.job', required=True, ondelete='cascade', index=True)
    author = fields.Selection([('employer', 'Employer'), ('assistant', 'Assistant')], required=True)
    body = fields.Text(required=True)

    @api.model
    def history(self, job):
        return [{'author': m.author, 'body': m.body} for m in job.chat_message_ids]
