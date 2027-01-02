import secrets

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import html2plaintext, plaintext2html

from .catalog import (AVAILABILITY, CAREER_LEVEL, EDUCATION_LEVEL, EXPERIENCE, GENDER, LANGUAGE_LEVELS,
                      PAY_PERIOD, WORKPLACE)
from .hr_applicant import CLOSED


class HrJob(models.Model):
    _inherit = 'hr.job'

    jabjob_moderated = fields.Boolean('Taken down by moderation', copy=False,
                                      help='The employer cannot open it again. Untick to allow it.')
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
                               help='Second link of the job, for invited people: the video questions in one sitting.')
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

    def jabjob_use_own_description(self, text):
        """The employer said or pasted a whole description: keep it as theirs, tidied line by line."""
        from ..services import ai
        self.ensure_one()
        lines = [ai._basic_tidy(line) if line.strip() else '' for line in (text or '').splitlines()]
        text = '\n'.join(lines).strip()[:6000]
        if text and self._plain(self.description) in ('', self._plain(self.description_auto)):
            self.write({'description': plaintext2html(text), 'description_auto': False})

    def jabjob_write_description(self, use_ai=True):
        from ..services import ai
        for job in self:
            job.jabjob_set_description(ai.write_description(self.env, job, use_ai=use_ai))

    def casting_filters_active(self):
        self.ensure_one()
        return bool(self.is_casting and self.casting_approved)

    def action_jabjob_publish(self):
        for job in self:
            if job.jabjob_moderated:
                raise UserError('JabJob closed this job after reports. Contact support if you think this is a mistake.')
            if not job.jabjob_role_id and not job.category_id:
                raise UserError('Pick a role or a category before publishing.')
            if not job.question_ids:
                raise UserError('Add at least one video reply question.')
            from .team import verification_required
            org = job.employer_id
            if org and not org.jabjob_verified and verification_required(self.env) \
                    and not self.env.context.get('jabjob_skip_verify') and not job.jabjob_published_date:
                # Ready on the employer's side. It goes live by itself when the company is verified; the job
                # page asks for the company papers when they are still missing.
                job.jabjob_state = 'pending'
                continue
            if not job._plain(job.description):
                job.jabjob_write_description()
            vals = {'jabjob_state': 'published'}
            if job.jabjob_state == 'closed':
                # Open again: an old closing date or a full team would close it right back
                if job.close_date and job.close_date < fields.Date.context_today(job):
                    vals['close_date'] = False
                hired = len(job.jabjob_hired())
                if hired >= (job.headcount or 1):
                    vals.update(headcount=hired + 1, no_of_recruitment=hired + 1)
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

    # -- questions, hires and interview times --------------------------------------
    def jabjob_set_questions(self, items):
        """Save the job's questions (texts, or dicts with ``text`` and ``max_seconds``). A question that stays
        keeps its record, so answers already recorded for it are not lost."""
        self.ensure_one()
        Question = self.env['jabjob.job.question'].sudo()
        old = self.sudo().question_ids
        keep = Question
        for i, item in enumerate(items):
            item = item if isinstance(item, dict) else {'text': item}
            text = item['text'].strip()
            question = (old - keep).filtered(lambda q: (q.text or '').strip() == text)[:1]
            vals = {'sequence': i}
            if item.get('max_seconds'):
                vals['max_seconds'] = item['max_seconds']
            if question:
                question.write(vals)
            else:
                question = Question.create(dict(vals, job_id=self.id, text=text))
            keep |= question
        (old - keep).unlink()
        self.invalidate_recordset(['question_ids'])

    def jabjob_hired(self):
        self.ensure_one()
        return self.env['hr.applicant'].sudo().search([('job_id', '=', self.id)]).filtered(
            lambda a: a.jabjob_status == 'hired')

    def jabjob_still_waiting(self):
        """People who still wait for a yes or no. An open offer is not one of them: it is theirs to answer."""
        self.ensure_one()
        return self.env['hr.applicant'].sudo().search([('job_id', '=', self.id)]).filtered(
            lambda a: a.jabjob_status not in CLOSED + ('hired', 'offer'))

    def jabjob_close_if_filled(self):
        """Everyone is hired: stop taking applications and tell the team. Nobody is turned down by this."""
        for job in self.filtered(lambda j: j.is_jabjob and j.jabjob_state == 'published'):
            hired = len(job.jabjob_hired())
            if hired < (job.headcount or 1):
                continue
            job.action_jabjob_close()
            if job.employer_id:
                self.env['jabjob.inbox'].post_employer(
                    job.employer_id, 'job_filled', link=f'/employer/jobs/{job.id}', job=job, push=True,
                    values={'job': job.name, 'n': hired})

    def jabjob_free_slots(self):
        self.ensure_one()
        return self.sudo().slot_ids.filtered(lambda s: not s.applicant_id and s.start > fields.Datetime.now())

    def jabjob_waiting_for_times(self):
        """Invited to an interview, without a time yet."""
        self.ensure_one()
        apps = self.env['hr.applicant'].sudo().search([('job_id', '=', self.id)]).filtered(
            lambda a: a.jabjob_status == 'round2')
        return apps - self.env['jabjob.slot'].sudo().search([('applicant_id', 'in', apps.ids)]).applicant_id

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
