import secrets

from odoo import api, fields, models
from odoo.exceptions import UserError

from .catalog import AVAILABILITY, EXPERIENCE, GENDER, LANGUAGE_LEVELS, PAY_PERIOD


class HrJob(models.Model):
    _inherit = 'hr.job'

    jabjob_state = fields.Selection([
        ('draft', 'Being described'),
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

    # Casting guardrail
    is_casting = fields.Boolean(related='jabjob_role_id.is_casting', store=True)
    casting_approved = fields.Boolean(
        tracking=True, help='Set by JabJob staff. Gender, age and look filters work only once approved.')
    casting_gender = fields.Selection(GENDER)
    casting_age_min = fields.Integer('Playing age from')
    casting_age_max = fields.Integer('Playing age to')

    share_token = fields.Char(default=lambda s: secrets.token_urlsafe(9), copy=False, index=True)
    chat_message_ids = fields.One2many('jabjob.chat.message', 'job_id', string='Job chat')
    slot_ids = fields.One2many('jabjob.slot', 'job_id', string='Round 2 slots')
    jabjob_published_date = fields.Datetime('First published', copy=False, index=True)
    swipe_ids = fields.One2many('jabjob.swipe', 'job_id', string='Swipes')

    _share_token_uniq = models.Constraint('unique(share_token)', 'Share link must be unique.')

    def casting_filters_active(self):
        self.ensure_one()
        return bool(self.is_casting and self.casting_approved)

    def action_jabjob_publish(self):
        for job in self:
            if not job.jabjob_role_id:
                raise UserError('Pick a role before publishing.')
            if not job.question_ids:
                raise UserError('Add at least one video reply question.')
            vals = {'jabjob_state': 'published'}
            if 'is_published' in job._fields:
                vals['is_published'] = True
            if not job.jabjob_published_date:
                # Opening a new job uses one of the plan's jobs (re-opening a closed one does not)
                self.env['jabjob.subscription'].check_quota(job.employer_id, 'job')
                vals['jabjob_published_date'] = fields.Datetime.now()
            job.write(vals)

    def action_jabjob_close(self):
        self.write({'jabjob_state': 'closed'})

    def action_approve_casting(self):
        self.write({'casting_approved': True})

    def to_api(self, detail=False):
        self.ensure_one()
        data = {
            'id': self.id,
            'title': self.name,
            'state': self.jabjob_state,
            'employer': self.employer_id.name,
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
