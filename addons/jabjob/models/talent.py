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
    def search_pool(self, org, role_id=None, area_id=None, lang_code=None, availability=None, limit=20):
        """Candidates with a published Vesume that this company has not swiped yet.
        Featured first, then the newest Vesumes."""
        marked = self.search([('org_id', '=', org.id)]).candidate_id
        domain = [('id', 'not in', marked.ids), ('active', '=', True),
                  ('video_ids.kind', '=', 'vesume'), ('video_ids.state', '=', 'published')]
        if role_id:
            domain.append(('role_ids', 'in', [int(role_id)]))
        if area_id:
            domain.append(('area_id', '=', int(area_id)))
        if lang_code:
            domain.append(('language_line_ids.language_id.code', '=', lang_code))
        if availability:
            domain.append(('availability', '=', availability))
        Candidate = self.env['jabjob.candidate']
        total = Candidate.search_count(domain)
        now = fields.Datetime.now()
        featured = Candidate.search(domain + [('featured_until', '>', now)], order='featured_until desc', limit=limit)
        rest = Candidate.search(domain + [('id', 'not in', featured.ids)], order='write_date desc',
                                limit=max(0, limit - len(featured)))
        return total, featured | rest
