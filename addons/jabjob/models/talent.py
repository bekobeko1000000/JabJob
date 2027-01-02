"""Talent search (swipe through the whole candidate pool), featured candidates, top employers."""
from datetime import timedelta

from odoo import api, fields, models


class CandidateFeatured(models.Model):
    _inherit = 'jabjob.candidate'

    featured_until = fields.Datetime(
        help='Featured candidates are shown first to employers (search and job decks) until this date.')

    def jabjob_is_featured(self):
        self.ensure_one()
        return bool(self.featured_until and self.featured_until > fields.Datetime.now())

    def jabjob_can_be_invited(self):
        """Employers can contact this person first: an open account, looking for a job, with a Vesume."""
        self.ensure_one()
        return bool(self.active and self.user_id.active and self.job_status != 'not_looking' and self.best_vesume_id)

    def action_feature_30(self):
        for cand in self:
            start = max(cand.featured_until or fields.Datetime.now(), fields.Datetime.now())
            cand.featured_until = start + timedelta(days=30)

    def action_unfeature(self):
        self.featured_until = False


class ResPartnerTop(models.Model):
    _inherit = 'res.partner'

    jabjob_top_employer = fields.Boolean(
        'Top employer', help='Shown in the "Top employers" strip on the candidates\' Jobs tab, with a badge.')


class TalentMark(models.Model):
    """An employer's swipe in talent search: saved for later (right) or skipped (left)."""
    _name = 'jabjob.talent.mark'
    _description = 'Talent search swipe'
    _order = 'id desc'

    org_id = fields.Many2one('res.partner', required=True, index=True, ondelete='cascade')
    candidate_id = fields.Many2one('jabjob.candidate', required=True, index=True, ondelete='cascade')
    user_id = fields.Many2one('res.users')
    kind = fields.Selection([('saved', 'Saved'), ('skipped', 'Skipped')], required=True)
    job_id = fields.Many2one('hr.job', help='The job the candidate was shortlisted for, if any.')
    applicant_id = fields.Many2one('hr.applicant', ondelete='set null')

    _uniq = models.Constraint('unique(org_id, candidate_id)', 'One mark per candidate and company.')

    @api.model
    def search_pool(self, org, role_id=None, area_id=None, lang_code=None, availability=None, limit=20,
                    filters=None):
        """Candidates with a published Vesume, or who answered this company's questions, not swiped yet.
        People who answered this company first, then featured, then the newest Vesumes."""
        marked = self.search([('org_id', '=', org.id)]).candidate_id
        answered = self.env['hr.applicant'].search(
            [('job_id.employer_id', '=', org.id), ('answers_date', '!=', False)]).jabjob_candidate_id
        domain = [('id', 'not in', marked.ids), ('active', '=', True), '|', ('id', 'in', answered.ids),
                  '&', ('video_ids.kind', '=', 'vesume'), ('video_ids.state', '=', 'published')]
        if role_id:
            domain.append(('role_ids', 'in', [int(role_id)]))
        if area_id:
            domain.append(('area_id', '=', int(area_id)))
        if lang_code:
            domain.append(('language_line_ids.language_id.code', '=', lang_code))
        if availability:
            domain.append(('availability', '=', availability))
        domain += talent_filter_domain(filters or {})
        domain.append(('job_status', '!=', 'not_looking'))
        Candidate = self.env['jabjob.candidate']
        total = Candidate.search_count(domain)
        now = fields.Datetime.now()
        own = Candidate.search(domain + [('id', 'in', answered.ids)], order='write_date desc', limit=limit)
        domain.append(('id', 'not in', own.ids))
        featured = Candidate.search(domain + [('featured_until', '>', now)], order='featured_until desc',
                                    limit=limit - len(own)) if len(own) < limit else Candidate
        rest = Candidate.search(domain + [('id', 'not in', featured.ids)], order='write_date desc',
                                limit=limit - len(own) - len(featured)) \
            if len(own) + len(featured) < limit else Candidate
        return total, own | featured | rest


def talent_filter_domain(f):
    """Extra talent search / applicant filters (all optional). Keys: category_id, career_level,
    years_min, years_max, education_level (minimum), pay_max, lang_level (with lang_code), city,
    job_status, licence, has_car, clips (has proof clips), workplace, age_min, age_max, nationality_id."""
    from .catalog import CAREER_LEVEL, EDUCATION_LEVEL, EDUCATION_RANK, LEVEL_RANK
    d = []
    def num(key):
        try:
            return int(float(f.get(key))) if f.get(key) not in (None, '') else None
        except (TypeError, ValueError):
            return None
    if num('category_id'):
        d.append(('category_ids', 'in', [num('category_id')]))
    if f.get('career_level') in dict(CAREER_LEVEL):
        d.append(('career_level', '=', f['career_level']))
    if num('years_min') is not None:
        d.append(('years_experience', '>=', num('years_min')))
    if num('years_max') is not None:
        d.append(('years_experience', '<=', num('years_max')))
    if f.get('education_level') in dict(EDUCATION_LEVEL):
        ok = [k for k, r in EDUCATION_RANK.items() if r >= EDUCATION_RANK[f['education_level']]]
        d.append(('education_level', 'in', ok))
    if num('pay_max'):
        d += ['|', ('pay_min', '=', 0), ('pay_min', '<=', num('pay_max'))]
    lang_code = f.get('lang_code') or f.get('lang')
    if lang_code and f.get('lang_level') in LEVEL_RANK:
        ok = [k for k, r in LEVEL_RANK.items() if r >= LEVEL_RANK[f['lang_level']]]
        d += [('language_line_ids.language_id.code', '=', lang_code), ('language_line_ids.level', 'in', ok)]
    if f.get('city'):
        d.append(('area_id.city', '=', f['city']))
    if f.get('job_status') in ('active', 'open'):
        d.append(('job_status', '=', f['job_status']))
    if f.get('licence'):
        d.append(('driving_licence', '=', True))
    if f.get('has_car'):
        d.append(('has_car', '=', True))
    if f.get('clips'):
        d += [('video_ids.kind', '=', 'clip'), ('video_ids.state', '=', 'published')]
    if f.get('workplace') in ('onsite', 'hybrid', 'remote'):
        d.append(('workplace', 'in', [f['workplace'], 'any', False]))
    this_year = fields.Date.today().year
    if num('age_min'):
        d.append(('birth_year', '<=', this_year - num('age_min')))
    if num('age_max'):
        d += [('birth_year', '!=', 0), ('birth_year', '>=', this_year - num('age_max'))]
    if num('nationality_id'):
        d.append(('nationality_id', '=', num('nationality_id')))
    return d
