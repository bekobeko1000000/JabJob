import secrets

from odoo import api, fields, models

from .catalog import (AVAILABILITY, CAREER_LEVEL, EDUCATION_LEVEL, EXPERIENCE, GENDER, JOB_STATUS,
                      LANGUAGE_LEVELS, MILITARY_STATUS, PAY_PERIOD, WORKPLACE)


class JabjobCandidate(models.Model):
    """A candidate's reusable skill profile. One per portal user."""
    _name = 'jabjob.candidate'
    _description = 'JabJob candidate'
    _inherit = ['mail.thread']
    _order = 'create_date desc'

    name = fields.Char(related='partner_id.name', store=True, readonly=False)
    partner_id = fields.Many2one('res.partner', required=True, ondelete='cascade', index=True)
    user_id = fields.Many2one('res.users', index=True)
    phone = fields.Char(related='partner_id.phone', readonly=False)
    active = fields.Boolean(default=True)

    role_ids = fields.Many2many('jabjob.role', string='Roles')
    skill_ids = fields.Many2many('jabjob.skill', string='Skills')
    language_line_ids = fields.One2many('jabjob.candidate.language', 'candidate_id', string='Languages')
    area_id = fields.Many2one('jabjob.area', string='Area')
    availability = fields.Selection(AVAILABILITY)
    start_date = fields.Date('Can start on')
    experience = fields.Selection(EXPERIENCE)
    pay_min = fields.Float('Expected pay from')
    pay_max = fields.Float('Expected pay to')
    pay_period = fields.Selection(PAY_PERIOD, default='month')
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    hide_pay = fields.Boolean('Hide expected pay from employers')

    # Career interests (what Wuzzuf asks too; filled by hand or confirmed from the Vesume)
    career_level = fields.Selection(CAREER_LEVEL)
    years_experience = fields.Integer('Years of experience')
    job_titles = fields.Char(help='Job titles the candidate wants, comma separated.')
    category_ids = fields.Many2many('jabjob.category', string='Job categories')
    job_type_ids = fields.Char('Job types', help='Comma-separated availability keys the candidate is open to.')
    workplace = fields.Selection(WORKPLACE + [('any', 'Any')], default='any')
    job_status = fields.Selection(JOB_STATUS, default='active', required=True,
                                  help='Not looking hides the candidate from employer talent search.')
    # Background
    education_level = fields.Selection(EDUCATION_LEVEL)
    experience_ids = fields.One2many('jabjob.candidate.experience', 'candidate_id', string='Work history')
    education_ids = fields.One2many('jabjob.candidate.education', 'candidate_id', string='Education')
    # Personal facts employers in Egypt commonly filter on (all optional)
    birth_year = fields.Integer()
    nationality_id = fields.Many2one('res.country', string='Nationality')
    military_status = fields.Selection(MILITARY_STATUS, help='Egypt, men only.')
    driving_licence = fields.Boolean()
    has_car = fields.Boolean('Has a car')

    # Casting attributes: only used when a job's role is a casting role.
    gender = fields.Selection(GENDER)
    playing_age_min = fields.Integer()
    playing_age_max = fields.Integer()
    height_cm = fields.Integer('Height (cm)')
    look = fields.Char()
    accents = fields.Char()

    video_ids = fields.One2many('jabjob.video', 'candidate_id', string='Videos')
    vesume_ids = fields.One2many(
        'jabjob.video', 'candidate_id', string='Vesumes',
        domain=[('kind', '=', 'vesume')])
    best_vesume_id = fields.Many2one('jabjob.video', compute='_compute_best_vesume')
    applicant_ids = fields.One2many('hr.applicant', 'jabjob_candidate_id', string='Applications')

    public_slug = fields.Char(
        default=lambda s: secrets.token_urlsafe(8), copy=False, index=True,
        help='Used for the public skill card link.')
    skill_card_public = fields.Boolean(default=True)
    headline = fields.Char(help='One line under the name, e.g. "Hotel receptionist, 3 years, English and Arabic".')
    main_vesume_id = fields.Many2one('jabjob.video', string='Main Vesume', ondelete='set null',
                                     help='Chosen by the candidate: shown first on the skill card and for jobs '
                                          'without a Vesume for their role.')
    portfolio_ids = fields.One2many('jabjob.portfolio.item', 'candidate_id', string='Portfolio')
    saved_job_ids = fields.One2many('jabjob.saved.job', 'candidate_id', string='Saved jobs')
    alert_ids = fields.One2many('jabjob.job.alert', 'candidate_id', string='Job alerts')
    follow_ids = fields.One2many('jabjob.follow', 'candidate_id', string='Companies followed')
    consent_date = fields.Datetime(help='When the candidate accepted video processing and storage.')

    _partner_uniq = models.Constraint('unique(partner_id)', 'This contact already has a candidate profile.')
    _slug_uniq = models.Constraint('unique(public_slug)', 'Skill card link must be unique.')

    @api.depends('video_ids.state', 'video_ids.kind', 'video_ids.communication_score', 'main_vesume_id')
    def _compute_best_vesume(self):
        for cand in self:
            published = cand.video_ids.filtered(lambda v: v.kind == 'vesume' and v.state == 'published')
            if cand.main_vesume_id in published:
                cand.best_vesume_id = cand.main_vesume_id
                continue
            cand.best_vesume_id = published.sorted(
                lambda v: (v.communication_score or 0, v.create_date), reverse=True)[:1]

    def vesume_for_role(self, role):
        """The published Vesume to show for a role, falling back to the best one."""
        self.ensure_one()
        published = self.video_ids.filtered(lambda v: v.kind == 'vesume' and v.state == 'published')
        for_role = published.filtered(lambda v: v.role_id == role).sorted('create_date', reverse=True)
        return for_role[:1] or self.best_vesume_id

    # ------------------------------------------------------------------
    @api.model
    def create_application(self, candidate, job, origin='applied', stage_key='applied', vesume=None):
        """Create the Odoo applicant that links a candidate to a job."""
        from ..services import matching
        Applicant = self.env['hr.applicant'].with_context(active_test=False)
        existing = Applicant.search([('job_id', '=', job.id), ('jabjob_candidate_id', '=', candidate.id)], limit=1)
        if existing:
            return existing
        # Two taps at the same moment: the second one waits here, fails, is run again by Odoo and
        # then finds the first one's application instead of adding another.
        self.env.cr.execute('UPDATE jabjob_candidate SET write_date = write_date WHERE id = %s', [candidate.id])
        vesume = vesume or candidate.vesume_for_role(job.jabjob_role_id)
        score, _reasons = matching.score(candidate, job)
        app = Applicant.create({
            'partner_id': candidate.partner_id.id,
            'partner_name': candidate.name,
            'job_id': job.id,
            'company_id': job.company_id.id,
            'jabjob_candidate_id': candidate.id,
            'vesume_id': vesume.id if vesume else False,
            'jabjob_origin': origin,
            'match_score': score,
            'stage_id': self.env['hr.applicant']._jj_stage(stage_key).id,
            'salary_expected': candidate.pay_max or candidate.pay_min or 0.0,
        })
        if origin == 'applied' and job.employer_id and not self.env.context.get('jabjob_no_new_applicant_post'):
            self.env['jabjob.inbox'].post_employer(
                job.employer_id, 'new_applicant', link=f'/employer/jobs/{job.id}/deck', applicant=app,
                push=True, values={'name': candidate.name, 'job': job.name})
        return app

    @api.model
    def card_for_employer(self, candidate, job=None):
        """What an employer sees on a swipe card. No phone or email before
        round 2; casting attributes only for approved casting jobs."""
        from ..services import matching
        vesume = candidate.vesume_for_role(job.jabjob_role_id) if job else candidate.best_vesume_id
        card = {
            'id': candidate.id,
            'name': candidate.name,
            'area': candidate.area_id.display_name or None,
            'roles': [r.name for r in candidate.role_ids],
            'skills': [s.name for s in candidate.skill_ids],
            'languages': [{'name': l.language_id.name, 'code': l.language_id.code, 'level': l.level,
                           'heard': l.ai_level} for l in candidate.language_line_ids],
            'availability': candidate.availability,
            'start_date': fields.Date.to_string(candidate.start_date) if candidate.start_date else None,
            'experience': candidate.experience,
            'pay': None if candidate.hide_pay else {
                'min': candidate.pay_min, 'max': candidate.pay_max, 'period': candidate.pay_period,
                'currency': candidate.currency_id.name},
            'vesume': vesume.to_api() if vesume else None,
            'career_level': candidate.career_level or None,
            'years_experience': candidate.years_experience or None,
            'job_titles': [t.strip() for t in (candidate.job_titles or '').split(',') if t.strip()],
            'categories': [c.name for c in candidate.category_ids],
            'workplace': candidate.workplace or 'any',
            'job_status': candidate.job_status,
            'education_level': candidate.education_level or None,
            'experiences': candidate.experience_ids.to_api(),
            'educations': candidate.education_ids.to_api(),
            'age': (fields.Date.today().year - candidate.birth_year) if candidate.birth_year else None,
            'nationality': candidate.nationality_id.name or None,
            'military_status': candidate.military_status or None,
            'driving_licence': candidate.driving_licence,
            'has_car': candidate.has_car,
            'clips': [v.to_api() for v in candidate.video_ids.filtered(
                lambda v: v.kind == 'clip' and v.state == 'published')],
            'featured': candidate.jabjob_is_featured(),
            'headline': candidate.headline or '',
        }
        if job:
            score, reasons = matching.score(candidate, job)
            card['match'] = {'score': score, 'reasons': reasons}
            if job.casting_filters_active():
                card['casting'] = {'gender': candidate.gender, 'playing_age_min': candidate.playing_age_min,
                                   'playing_age_max': candidate.playing_age_max,
                                   'height_cm': candidate.height_cm, 'look': candidate.look,
                                   'accents': candidate.accents}
        return card


class JabjobCandidateLanguage(models.Model):
    _name = 'jabjob.candidate.language'
    _description = 'Candidate spoken language'

    candidate_id = fields.Many2one('jabjob.candidate', required=True, ondelete='cascade')
    language_id = fields.Many2one('jabjob.language', required=True)
    level = fields.Selection(LANGUAGE_LEVELS, required=True, default='conversational',
                             help='Level claimed by the candidate.')
    ai_level = fields.Selection(LANGUAGE_LEVELS, string='Level heard',
                                help='Spoken level suggested by the communication check. A hint only.')

    _lang_uniq = models.Constraint('unique(candidate_id, language_id)', 'Each language once per candidate.')


class JabjobCandidateExperience(models.Model):
    """A past or current job. Can carry a short video ("what I did there")."""
    _name = 'jabjob.candidate.experience'
    _description = 'Candidate work history'
    _order = 'is_current desc, date_start desc, id desc'

    candidate_id = fields.Many2one('jabjob.candidate', required=True, ondelete='cascade', index=True)
    title = fields.Char(required=True)
    company = fields.Char()
    category_id = fields.Many2one('jabjob.category')
    date_start = fields.Date()
    date_end = fields.Date()
    is_current = fields.Boolean('I work here now')
    summary = fields.Char(help='One line about what you did.')
    video_id = fields.Many2one('jabjob.video', ondelete='set null', help='Proof clip about this job.')

    def to_api(self):
        return [{'id': e.id, 'title': e.title, 'company': e.company or '',
                 'category_id': e.category_id.id or None, 'category': e.category_id.name or None,
                 'date_start': fields.Date.to_string(e.date_start) if e.date_start else None,
                 'date_end': fields.Date.to_string(e.date_end) if e.date_end else None,
                 'is_current': e.is_current, 'summary': e.summary or '',
                 'video': e.video_id.to_api() if e.video_id and e.video_id.state == 'published' else None}
                for e in self]


class JabjobCandidateEducation(models.Model):
    _name = 'jabjob.candidate.education'
    _description = 'Candidate education'
    _order = 'year desc, id desc'

    candidate_id = fields.Many2one('jabjob.candidate', required=True, ondelete='cascade', index=True)
    level = fields.Selection(EDUCATION_LEVEL, required=True, default='bachelor')
    school = fields.Char('School or university')
    field_of_study = fields.Char()
    year = fields.Integer('Graduation year')

    def to_api(self):
        return [{'id': e.id, 'level': e.level, 'school': e.school or '', 'field': e.field_of_study or '',
                 'year': e.year or None} for e in self]
