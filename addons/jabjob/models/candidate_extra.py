"""Candidate extras: CV-free portfolio, saved jobs, job alerts, profile completeness."""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..services import texts

MAX_PORTFOLIO = 12
MAX_ALERTS = 10
ALERT_EVERY = timedelta(hours=20)  # at most about one alert message a day


class JabjobPortfolioItem(models.Model):
    _name = 'jabjob.portfolio.item'
    _description = 'Portfolio item (photo, certificate or link)'
    _order = 'sequence, id'

    candidate_id = fields.Many2one('jabjob.candidate', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    kind = fields.Selection([('photo', 'Photo of my work'), ('certificate', 'Certificate'), ('link', 'Link')],
                            required=True, default='photo')
    title = fields.Char(required=True)
    url = fields.Char()
    image = fields.Image(max_width=1600, max_height=1600, attachment=True)

    @api.constrains('candidate_id')
    def _check_max(self):
        for item in self:
            if len(item.candidate_id.portfolio_ids) > MAX_PORTFOLIO:
                raise UserError(f'Up to {MAX_PORTFOLIO} portfolio items.')

    def to_api(self):
        return [{'id': i.id, 'kind': i.kind, 'title': i.title, 'url': i.url or None,
                 'image_url': f'/api/jabjob/public/portfolio/{i.id}/image' if i.image else None} for i in self]


class JabjobSavedJob(models.Model):
    _name = 'jabjob.saved.job'
    _description = 'Job saved by a candidate'
    _order = 'id desc'

    candidate_id = fields.Many2one('jabjob.candidate', required=True, ondelete='cascade', index=True)
    job_id = fields.Many2one('hr.job', required=True, ondelete='cascade', index=True)

    _uniq = models.Constraint('unique(candidate_id, job_id)', 'Job already saved.')


class JabjobJobAlert(models.Model):
    _name = 'jabjob.job.alert'
    _description = 'Job alert (saved search)'
    _order = 'id desc'

    candidate_id = fields.Many2one('jabjob.candidate', required=True, ondelete='cascade', index=True)
    name = fields.Char(required=True)
    q = fields.Char('Words')
    role_id = fields.Many2one('jabjob.role', ondelete='cascade')
    city = fields.Char()
    availability = fields.Char()
    active = fields.Boolean(default=True)
    checked_until = fields.Datetime(default=fields.Datetime.now, help='Jobs published before this were looked at.')
    last_sent = fields.Datetime()
    sent_count = fields.Integer()

    def _domain(self):
        self.ensure_one()
        domain = [('is_jabjob', '=', True), ('jabjob_state', '=', 'published')]
        if not self.candidate_id.jabjob_demo:
            domain.append(('jabjob_demo', '=', False))  # no WhatsApp alerts about demo jobs
        if self.q:
            domain += ['|', '|', '|', ('name', 'ilike', self.q), ('jabjob_role_id.name', 'ilike', self.q),
                       ('employer_id.name', 'ilike', self.q), ('area_id.name', 'ilike', self.q)]
        if self.role_id:
            domain.append(('jabjob_role_id', '=', self.role_id.id))
        if self.city:
            domain.append(('area_id.city', '=', self.city))
        if self.availability:
            domain.append(('availability', '=', self.availability))
        return domain

    def to_api(self):
        return [{'id': a.id, 'name': a.name, 'q': a.q or '', 'role_id': a.role_id.id or None,
                 'role': a.role_id.name or None, 'city': a.city or None, 'availability': a.availability or None,
                 'sent_count': a.sent_count} for a in self]

    @api.model
    def _cron_send(self):
        """New jobs for each alert: one message (WhatsApp, push and the bell) listing them."""
        now = fields.Datetime.now()
        for alert in self.sudo().search([]):
            if alert.last_sent and alert.last_sent > now - ALERT_EVERY:
                continue
            cand = alert.candidate_id
            if not cand.active or not cand.user_id.active:
                continue
            jobs = self.env['hr.job'].sudo().search(
                alert._domain() + [('jabjob_published_date', '>', alert.checked_until),
                                   ('jabjob_published_date', '<=', now)], order='jabjob_published_date desc')
            applied = cand.applicant_ids.with_context(active_test=False).job_id
            jobs -= applied
            if not jobs:
                alert.checked_until = now
                continue
            lang = texts.lang_of(cand.partner_id)
            titles = ', '.join(f'{j.name} ({j.employer_id.name})' for j in jobs[:3]) + (' …' if len(jobs) > 3 else '')
            self.env['jabjob.notification'].notify(
                cand.partner_id, 'job_alert',
                texts.text('job_alert', lang, count=len(jobs), name=alert.name, titles=titles))
            alert.write({'checked_until': now, 'last_sent': now, 'sent_count': alert.sent_count + 1})


class JabjobCandidate(models.Model):
    _inherit = 'jabjob.candidate'

    def completeness(self):
        """How complete the profile is, and what to add next (in order of impact)."""
        self.ensure_one()
        checks = [
            ('vesume', 25, bool(self.best_vesume_id)),
            ('roles', 8, bool(self.role_ids or self.job_titles)),
            ('career', 8, bool(self.career_level)),
            ('experience', 8, bool(self.experience_ids)),
            ('education', 6, bool(self.education_ids or self.education_level)),
            ('languages', 7, bool(self.language_line_ids)),
            ('clips', 6, bool(self.video_ids.filtered(lambda v: v.kind == 'clip' and v.state == 'published'))),
            ('photo', 7, bool(self.partner_id.image_128)),
            ('area', 6, bool(self.area_id)),
            ('availability', 5, bool(self.availability)),
            ('headline', 5, bool(self.headline)),
            ('skills', 4, bool(self.skill_ids)),
            ('pay', 3, bool(self.pay_min or self.pay_max)),
            ('portfolio', 2, bool(self.portfolio_ids)),
        ]
        score = sum(w for _k, w, ok in checks if ok)
        return {'score': score, 'missing': [k for k, _w, ok in checks if not ok]}
