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
    is_casting = fields.Boolean(
        help='Casting and modelling roles may filter on gender, playing age and look. '
             'JabJob staff must approve each casting job.')

    _name_uniq = models.Constraint('unique(name)', 'A role with this name already exists.')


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


class JabjobLanguage(models.Model):
    _name = 'jabjob.language'
    _description = 'Spoken language'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True, help='ISO 639-1 code, e.g. en, ar.')
    sequence = fields.Integer(default=10)

    _code_uniq = models.Constraint('unique(code)', 'Language code must be unique.')


class JabjobArea(models.Model):
    _name = 'jabjob.area'
    _description = 'City or district'
    _order = 'city, name'
    _rec_names_search = ['name', 'city']

    name = fields.Char(required=True, help='District, e.g. Dubai Marina.')
    city = fields.Char(required=True)
    country_id = fields.Many2one('res.country')
    latitude = fields.Float(digits=(9, 6))
    longitude = fields.Float(digits=(9, 6))

    @api.depends('name', 'city')
    def _compute_display_name(self):
        for area in self:
            area.display_name = f'{area.name}, {area.city}' if area.name != area.city else area.name
