"""Team hiring tools: per-member scorecards and company labels on applicants."""
from odoo import api, fields, models

SCORE = [('1', '1'), ('2', '2'), ('3', '3'), ('4', '4'), ('5', '5')]
CRITERIA = ('communication', 'skills', 'fit')


class JabjobScorecard(models.Model):
    """One team member's score for one applicant (after watching the videos)."""
    _name = 'jabjob.scorecard'
    _description = 'Applicant scorecard'
    _order = 'write_date desc'

    applicant_id = fields.Many2one('hr.applicant', required=True, ondelete='cascade', index=True)
    user_id = fields.Many2one('res.users', required=True, ondelete='cascade', index=True)
    overall = fields.Integer(required=True, help='1 to 5')
    communication = fields.Integer()
    skills = fields.Integer()
    fit = fields.Integer()
    recommend = fields.Selection([('yes', 'Hire'), ('maybe', 'Maybe'), ('no', 'No')])
    note = fields.Text()

    _uniq = models.Constraint('unique(applicant_id, user_id)', 'One scorecard per team member and applicant.')

    def to_api(self):
        return [{'id': s.id, 'user': s.user_id.name, 'user_id': s.user_id.id, 'overall': s.overall,
                 'communication': s.communication or None, 'skills': s.skills or None, 'fit': s.fit or None,
                 'recommend': s.recommend or None, 'note': s.note or '',
                 'date': fields.Datetime.to_string(s.write_date)} for s in self]

    @api.model
    def summary(self, cards):
        if not cards:
            return {'count': 0, 'average': None, 'hire': 0, 'maybe': 0, 'no': 0}
        return {'count': len(cards), 'average': round(sum(cards.mapped('overall')) / len(cards), 1),
                'hire': len(cards.filtered(lambda c: c.recommend == 'yes')),
                'maybe': len(cards.filtered(lambda c: c.recommend == 'maybe')),
                'no': len(cards.filtered(lambda c: c.recommend == 'no'))}


class JabjobLabel(models.Model):
    """A company's own label for applicants, e.g. "Night shift" or "Call back"."""
    _name = 'jabjob.label'
    _description = 'Applicant label'
    _order = 'name'

    org_id = fields.Many2one('res.partner', required=True, ondelete='cascade', index=True)
    name = fields.Char(required=True)
    color = fields.Integer(default=0)

    _uniq = models.Constraint('unique(org_id, name)', 'This label already exists.')

    def to_api(self):
        return [{'id': l.id, 'name': l.name, 'color': l.color} for l in self]
