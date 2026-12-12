import re
from odoo import api, fields, models

LANGUAGE_LEVELS = [
    ('basic', 'Basic'),
    ('conversational', 'Conversational'),
    ('fluent', 'Fluent'),
    ('native', 'Native'),
]
LEVEL_RANK = {'basic': 1, 'conversational': 2, 'fluent': 3, 'native': 4}

AVAILABILITY = [
    ('full_time', 'Full time'),
    ('part_time', 'Part time'),
    ('shifts', 'Shifts'),
    ('event_days', 'Event days'),
    ('internship', 'Internship'),
    ('freelance', 'Freelance'),
]

CAREER_LEVEL = [
    ('student', 'Student'),
    ('entry', 'Entry level'),
    ('experienced', 'Experienced (non-manager)'),
    ('manager', 'Manager'),
    ('senior', 'Senior management'),
]
CAREER_RANK = {'student': 0, 'entry': 1, 'experienced': 2, 'manager': 3, 'senior': 4}

WORKPLACE = [
    ('onsite', 'On-site'),
    ('hybrid', 'Hybrid'),
    ('remote', 'Remote'),
]

EDUCATION_LEVEL = [
    ('none', 'No formal education'),
    ('secondary', 'Secondary school'),
    ('diploma', 'Diploma / technical'),
    ('bachelor', "Bachelor's degree"),
    ('master', "Master's degree"),
    ('phd', 'Doctorate'),
]
EDUCATION_RANK = {k: i for i, (k, _l) in enumerate(EDUCATION_LEVEL)}

JOB_STATUS = [
    ('active', 'Actively looking'),
    ('open', 'Open to offers'),
    ('not_looking', 'Not looking'),
]

MILITARY_STATUS = [
    ('completed', 'Completed'),
    ('exempted', 'Exempted'),
    ('postponed', 'Postponed'),
    ('not_required', 'Not required'),
]

EXPERIENCE = [
    ('none', 'None'),
    ('lt1', 'Under 1 year'),
    ('1to3', '1 to 3 years'),
    ('3plus', '3+ years'),
]
EXPERIENCE_RANK = {'none': 0, 'lt1': 1, '1to3': 2, '3plus': 3}

PAY_PERIOD = [
    ('month', 'Per month'),
    ('day', 'Per day'),
    ('event', 'Per event'),
]

GENDER = [
    ('female', 'Female'),
    ('male', 'Male'),
]


class JabjobRole(models.Model):
    """A role template, e.g. Receptionist. Drives skill chips, the Vesume
    prompt and default follow-up questions."""
    _name = 'jabjob.role'
    _description = 'JabJob role template'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    keywords = fields.Char(
        help='Comma-separated words that identify this role in a job chat, '
             'e.g. "receptionist, front desk, reception".')
    skill_ids = fields.Many2many('jabjob.skill', string='Skill chips')
    vesume_prompt = fields.Text(
        translate=True,
        help='Shown to candidates when they write their Vesume script.')
    default_question_ids = fields.One2many('jabjob.role.question', 'role_id', string='Default questions')
    category_id = fields.Many2one('jabjob.category', string='Category', index=True)
    is_casting = fields.Boolean(
        help='Casting and modelling roles may filter on gender, playing age and look. '
             'JabJob staff must approve each casting job.')
    is_title = fields.Boolean(
        help='A plain job title from the all-industries list (no own prompt or questions). '
             'The 15 role templates have this off.')

    _name_uniq = models.Constraint('unique(name)', 'A role with this name already exists.')

    def _jj_is_ar(self):
        return (self.env.context.get('lang') or '').startswith('ar')

    def jj_prompt(self):
        """The Vesume prompt, or a generic one for a plain job title."""
        self.ensure_one()
        if self.vesume_prompt:
            return self.vesume_prompt
        if self._jj_is_ar():
            return f'عرّف بنفسك واحكيلنا عن خبرتك كـ{self.name}، وإيه أكتر حاجة بتعملها كويس.'
        return f'Introduce yourself and tell us about your experience as a {self.name}, and what you do best.'

    def jj_questions(self):
        """Default video questions: the template's own, or two generic ones for a plain title."""
        self.ensure_one()
        if self.default_question_ids:
            return [q.text for q in self.default_question_ids]
        if self._jj_is_ar():
            return [f'احكيلنا عن موقف صعب قابلك في شغلك كـ{self.name} واتصرفت فيه إزاي.',
                    'ليه عايز الشغلانة دي، وتقدر تبدأ إمتى؟']
        return [f'Tell us about a hard moment in your work as a {self.name} and how you handled it.',
                'Why do you want this job, and when can you start?']

    @api.model
    def _jabjob_load_arabic(self):
        """Turn on Arabic and load the Egyptian Arabic catalogue names (run on every update)."""
        from ..services.arabic_catalog import AR
        Lang = self.env['res.lang'].sudo()
        if not Lang._lang_get('ar_001'):
            Lang._activate_lang('ar_001')
        for xmlid, values in AR.items():
            rec = self.env.ref(f'jabjob.{xmlid}', raise_if_not_found=False)
            if not rec:
                continue
            for field, text in values.items():
                if field in rec._fields and rec._fields[field].translate:
                    rec.sudo().update_field_translations(field, {'ar_001': text})


class JabjobRoleQuestion(models.Model):
    _name = 'jabjob.role.question'
    _description = 'Default video question for a role'
    _order = 'sequence, id'

    role_id = fields.Many2one('jabjob.role', required=True, ondelete='cascade')
    sequence = fields.Integer(default=10)
    text = fields.Text(required=True, translate=True)


class JabjobSkill(models.Model):
    _name = 'jabjob.skill'
    _description = 'JabJob skill tag'
    _order = 'name'

    name = fields.Char(required=True, translate=True)
    keywords = fields.Char(help='Comma-separated words used to suggest this skill from a transcript.')
    role_ids = fields.Many2many('jabjob.role', string='Roles')

    _name_uniq = models.Constraint('unique(name)', 'A skill with this name already exists.')

    def keyword_list(self):
        self.ensure_one()
        words = [self.name.lower()]
        if self.keywords:
            words += [w.strip().lower() for w in self.keywords.split(',') if w.strip()]
        return words


class JabjobCategory(models.Model):
    """Job category / industry (all industries, beyond the role templates)."""
    _name = 'jabjob.category'
    _description = 'Job category'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    role_ids = fields.One2many('jabjob.role', 'category_id', string='Role templates')

    _name_uniq = models.Constraint('unique(name)', 'A category with this name already exists.')

    @api.model
    def _jabjob_load_titles(self):
        """Add the all-industries categories and job titles (services/job_titles.py) with
        their Arabic names. Runs on every update; never touches the 15 role templates."""
        from ..services.job_titles import CATEGORIES, iter_titles
        Data = self.env['ir.model.data'].sudo()
        Role = self.env['jabjob.role'].sudo().with_context(active_test=False)
        Lang = self.env['res.lang'].sudo()
        if not Lang._lang_get('ar_001'):
            Lang._activate_lang('ar_001')

        def ensure(model, xmlid, vals):
            rec = self.env.ref(f'jabjob.{xmlid}', raise_if_not_found=False)
            if rec:
                return rec, False
            rec = self.env[model].sudo().with_context(active_test=False).search(
                [('name', '=ilike', vals['name'])], limit=1)
            if not rec:
                rec = self.env[model].sudo().create(vals)
            Data.create({'module': 'jabjob', 'name': xmlid, 'model': model, 'res_id': rec.id, 'noupdate': True})
            return rec, True

        for xmlid, en, ar, seq in CATEGORIES:
            cat, _new = ensure('jabjob.category', xmlid, {'name': en, 'sequence': seq})
            cat.update_field_translations('name', {'ar_001': ar})
        taken = {n.lower() for n in Role.search([('is_title', '=', False)]).mapped('name')}
        seq = 1000
        for cat_xmlid, en, ar in iter_titles():
            seq += 1
            if en.lower() in taken:
                continue
            cat = self.env.ref(f'jabjob.{cat_xmlid}')
            slug = re.sub(r'[^a-z0-9]+', '_', en.lower()).strip('_')[:60]
            role, _new = ensure('jabjob.role', f'title_{slug}', {
                'name': en, 'category_id': cat.id, 'is_title': True, 'sequence': seq})
            role.update_field_translations('name', {'ar_001': ar})

    @api.model
    def _jabjob_link_roles(self):
        """Put each built-in role template in its category (roles without one only)."""
        from ..services.arabic_catalog import ROLE_CATEGORY
        for role_xmlid, cat_xmlid in ROLE_CATEGORY.items():
            role = self.env.ref(f'jabjob.{role_xmlid}', raise_if_not_found=False)
            cat = self.env.ref(f'jabjob.{cat_xmlid}', raise_if_not_found=False)
            if role and cat and not role.category_id:
                role.sudo().category_id = cat


class JabjobLanguage(models.Model):
    _name = 'jabjob.language'
    _description = 'Spoken language'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True, help='ISO 639-1 code, e.g. en, ar.')
    sequence = fields.Integer(default=10)

    _code_uniq = models.Constraint('unique(code)', 'Language code must be unique.')


CITY_AR = {'Cairo': 'القاهرة', 'Dubai': 'دبي', 'Riyadh': 'الرياض', 'Giza': 'الجيزة'}


class JabjobArea(models.Model):
    _name = 'jabjob.area'
    _description = 'City or district'
    _order = 'city, name'
    _rec_names_search = ['name', 'city']

    name = fields.Char(required=True, translate=True, help='District, e.g. Dubai Marina.')
    city = fields.Char(required=True)
    country_id = fields.Many2one('res.country')
    latitude = fields.Float(digits=(9, 6))
    longitude = fields.Float(digits=(9, 6))

    @api.depends('name', 'city')
    @api.depends_context('lang')
    def _compute_display_name(self):
        for area in self:
            city = area.city_label()
            sep = '، ' if (self.env.context.get('lang') or '').startswith('ar') else ', '
            area.display_name = f'{area.name}{sep}{city}' if area.name != city else area.name

    def city_label(self):
        """City name in the reader's language (``city`` itself stays the English filter key)."""
        self.ensure_one()
        if (self.env.context.get('lang') or '').startswith('ar'):
            return CITY_AR.get(self.city, self.city)
        return self.city
