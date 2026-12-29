"""Product analytics, kept in Odoo: no third-party trackers.

* ``jabjob.event``: a few app events that leave no other record (job link opened, app opened,
  sign-in started). No IP address, no device id; signed-in events keep the user.
* ``jabjob.kpi.day``: one row per day with the funnel numbers, rebuilt nightly from the
  records themselves (sign-ups, Vesumes, jobs, applications, shortlists, answers, hires,
  revenue). Menu JabJob > Analytics shows them as a graph, pivot or list.
"""
from datetime import datetime, time, timedelta

from odoo import api, fields, models

EVENTS = [
    ('app_open', 'App opened'),
    ('login_start', 'Sign-in started'),
    ('job_link_view', 'Job link opened'),
    ('skill_card_view', 'Skill card opened'),
    ('apply_start', 'Apply started from a job link'),
    ('vesume_record_start', 'Video recording started'),
    ('reply_record_start', 'Answer recording started'),
    ('camera_error', 'Camera did not open'),
    ('job_chat_start', 'Job chat started'),
    ('vesume_share_video', 'Vesume shared as a video'),
    ('hired_card_share', 'Hired card shared'),
]
PLATFORMS = [('web', 'Web'), ('android', 'Android'), ('ios', 'iPhone')]


class JabjobEvent(models.Model):
    _name = 'jabjob.event'
    _description = 'App event (analytics)'
    _order = 'id desc'
    _log_access = False

    name = fields.Selection(EVENTS, required=True, index=True)
    date = fields.Datetime(default=fields.Datetime.now, required=True, index=True)
    user_id = fields.Many2one('res.users', ondelete='set null', index=True)
    role = fields.Selection([('candidate', 'Candidate'), ('employer', 'Employer'), ('visitor', 'Visitor')],
                            default='visitor')
    platform = fields.Selection(PLATFORMS, default='web')
    lang = fields.Selection([('en', 'English'), ('ar', 'Arabic')], default='en')
    job_id = fields.Many2one('hr.job', ondelete='set null')
    source = fields.Char(help='utm_source or ?src= of the link, e.g. whatsapp, tiktok, qr. For a camera that did not open: where JabJob ran and the reason.')

    @api.model
    def _gc_old_events(self, days=400):
        self.search([('date', '<', fields.Datetime.now() - timedelta(days=days))]).unlink()


class JabjobKpiDay(models.Model):
    _name = 'jabjob.kpi.day'
    _description = 'JabJob numbers per day'
    _order = 'day desc'
    _rec_name = 'day'

    day = fields.Date(required=True, index=True)
    new_candidates = fields.Integer('New candidates', aggregator='sum')
    new_employers = fields.Integer('New employers', aggregator='sum')
    vesumes = fields.Integer('Vesumes published', aggregator='sum')
    jobs = fields.Integer('Jobs published', aggregator='sum')
    job_link_views = fields.Integer('Job link views', aggregator='sum')
    applications = fields.Integer(aggregator='sum')
    shortlisted = fields.Integer('Shortlisted (right swipes)', aggregator='sum')
    rejected = fields.Integer('Rejected (left swipes)', aggregator='sum')
    questions_sent = fields.Integer('Video questions sent', aggregator='sum')
    answers = fields.Integer('Answers received', aggregator='sum')
    round2 = fields.Integer('Round 2 invites', aggregator='sum')
    hires = fields.Integer(aggregator='sum')
    payments = fields.Integer('Payments', aggregator='sum')
    revenue_egp = fields.Float('Revenue (EGP, ex VAT)', aggregator='sum')
    active_users = fields.Integer('Active users', aggregator='max',
                                  help='Signed-in people who opened the app that day.')
    reports = fields.Integer('Reports', aggregator='sum')

    _day_uniq = models.Constraint('unique(day)', 'One row per day.')

    @api.model
    def _numbers(self, day):
        start = datetime.combine(day, time.min)
        end = start + timedelta(days=1)
        between = lambda f: [(f, '>=', start), (f, '<', end)]  # noqa: E731
        env = self.env
        Partner = env['res.partner'].with_context(active_test=False)
        App = env['hr.applicant'].with_context(active_test=False)
        paid = env['jabjob.payment'].search(between('paid_date') + [('state', '=', 'paid'), ('currency', '=', 'EGP')])
        users = env['jabjob.event'].search(between('date') + [('user_id', '!=', False)]).user_id
        return {
            'new_candidates': Partner.search_count(between('create_date') + [('jabjob_role', '=', 'candidate')]),
            'new_employers': env['res.users'].with_context(active_test=False).search_count(
                between('create_date') + [('partner_id.jabjob_role', '=', 'employer')]),
            'vesumes': env['jabjob.video'].search_count(between('published_date') + [('kind', '=', 'vesume')]),
            'jobs': env['hr.job'].with_context(active_test=False).search_count(between('jabjob_published_date')),
            'job_link_views': env['jabjob.event'].search_count(between('date') + [('name', '=', 'job_link_view')]),
            'applications': App.search_count(between('create_date') + [('jabjob_candidate_id', '!=', False)]),
            'shortlisted': env['jabjob.swipe'].search_count(between('create_date') + [('direction', '=', 'right'),
                                                                                      ('undone', '=', False)]),
            'rejected': env['jabjob.swipe'].search_count(between('create_date') + [('direction', '=', 'left'),
                                                                                   ('undone', '=', False)]),
            'questions_sent': App.search_count(between('questions_sent_date')),
            'answers': App.search_count(between('answers_date')),
            'round2': App.search_count(between('round2_invited_date')),
            'hires': App.search_count(between('hired_date')),
            'payments': len(paid),
            'revenue_egp': sum(p.amount - p.vat_amount for p in paid),
            'active_users': len(users),
            'reports': env['jabjob.report'].search_count(between('create_date')),
        }

    @api.model
    def rebuild(self, days=2):
        """Recompute the last ``days`` days (today included)."""
        today = fields.Date.context_today(self)
        for i in range(days):
            day = today - timedelta(days=i)
            vals = self._numbers(day)
            row = self.search([('day', '=', day)], limit=1)
            if row:
                row.write(vals)
            else:
                self.create(dict(vals, day=day))
        return True

    @api.model
    def _cron_rebuild(self):
        self.rebuild(days=3)
        self.env['jabjob.event']._gc_old_events()

    def action_rebuild_90(self):
        self.rebuild(days=90)
