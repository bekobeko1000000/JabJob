"""Personal data protection (Egypt PDPL, Law 151 of 2020).

* ``jabjob.consent``: one row per consent given or withdrawn, with the exact words shown,
  the policy version, time, IP and app language. Rows are never edited: a change of mind
  is a new row. This is the proof of consent the law asks for.
* ``jabjob.data.request``: the log of people's requests about their data (copy, correct,
  delete, object), whether made in the app or by email/WhatsApp, with a due date.
* ``jabjob.retention``: the daily clean-up that deletes data once its purpose is over.
  Periods are system parameters (``jabjob.retention.*``) so a lawyer's advice can change
  them without a code change.
"""
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

# Bump when the privacy policy, the terms or a consent text changes in a way people must
# agree to again. Everyone is asked once more on their next visit.
POLICY_VERSION = '2026-12-16'

PURPOSES = [
    ('terms', 'Terms of use and privacy policy'),
    ('video', 'Record, store and show my videos and profile to employers'),
    ('transfer', 'Processing by service providers outside Egypt'),
    ('marketing', 'News, tips and offers from JabJob'),
]
REQUIRED = {
    'candidate': ('terms', 'video', 'transfer'),
    'employer': ('terms', 'transfer'),
}
OPTIONAL = ('marketing',)

# The exact words shown in the app. Stored with every consent row, so we can prove what
# the person agreed to even after the app text changes. Keep web/src/i18n.tsx in step.
CONSENT_TEXTS = {
    'terms': {
        'en': 'I am 18 or older and I agree to the JabJob Terms of use and Privacy policy.',
        'ar': 'عندي 18 سنة أو أكتر وموافق على شروط استخدام JabJob وسياسة الخصوصية.',
    },
    'video': {
        'en': 'I agree that JabJob records and stores my videos, profile and answers, and shows them to '
              'employers who are hiring for roles that match me. I can delete any video or my account at any time.',
        'ar': 'موافق إن JabJob يسجّل ويحفظ فيديوهاتي وبروفايلي وإجاباتي، ويعرضها على أصحاب الشغل اللي بيدوّروا على '
              'وظايف مناسبة ليّا. أقدر أمسح أي فيديو أو حسابي في أي وقت.',
    },
    'transfer': {
        'en': 'I agree that my data is processed by the service providers listed in the Privacy policy, some of '
              'them outside Egypt (hosting, messages, AI transcripts and error reports), under contracts that protect it.',
        'ar': 'موافق إن بياناتي تتعالج عند مقدمي الخدمة المذكورين في سياسة الخصوصية، وبعضهم برّه مصر (الاستضافة '
              'والرسايل والتفريغ بالذكاء الاصطناعي وتقارير الأعطال)، بعقود بتحميها.',
    },
    'marketing': {
        'en': 'Send me news, tips and offers from JabJob (optional).',
        'ar': 'ابعتولي أخبار ونصايح وعروض من JabJob (اختياري).',
    },
}


def _lang_of(value):
    return 'ar' if (value or '').startswith('ar') else 'en'


class JabjobConsent(models.Model):
    _name = 'jabjob.consent'
    _description = 'Consent record (PDPL)'
    _order = 'date desc, id desc'

    partner_id = fields.Many2one('res.partner', string='Person', index=True, ondelete='set null')
    user_id = fields.Many2one('res.users', ondelete='set null')
    subject = fields.Char(help='Partner id at the time, kept if the person is later removed.', index=True)
    purpose = fields.Selection(PURPOSES, required=True, index=True)
    granted = fields.Boolean(help='Ticked = consent given; unticked = consent withdrawn or refused.')
    version = fields.Char('Policy version', required=True, default=POLICY_VERSION)
    text = fields.Text('Words shown', required=True)
    lang = fields.Selection([('en', 'English'), ('ar', 'Arabic')], default='en')
    channel = fields.Selection([('signup', 'Sign-up'), ('role_switch', 'Switched side'), ('update', 'Policy update'),
                                ('settings', 'Privacy settings'), ('staff', 'Recorded by staff')],
                               default='settings', required=True)
    date = fields.Datetime(default=fields.Datetime.now, required=True, index=True)
    ip = fields.Char('IP address')
    user_agent = fields.Char()

    def write(self, vals):
        if not self.env.context.get('jabjob_consent_gc'):
            raise UserError('Consent records cannot be changed. Record a new consent instead.')
        return super().write(vals)

    def unlink(self):
        if not self.env.context.get('jabjob_consent_gc'):
            raise UserError('Consent records cannot be deleted; the retention job removes old ones.')
        return super().unlink()

    # ------------------------------------------------------------------
    @api.model
    def record(self, partner, choices, channel='settings', lang='en', ip=None, user_agent=None, user=None):
        """Save consent choices: ``choices`` maps purpose -> True/False. Returns the new rows."""
        lang = _lang_of(lang)
        rows = self.browse()
        for purpose, granted in choices.items():
            if purpose not in CONSENT_TEXTS:
                continue
            rows |= self.sudo().create({
                'partner_id': partner.id, 'subject': str(partner.id), 'user_id': user.id if user else False,
                'purpose': purpose, 'granted': bool(granted), 'text': CONSENT_TEXTS[purpose][lang],
                'lang': lang, 'channel': channel, 'ip': ip, 'user_agent': (user_agent or '')[:250] or False,
            })
        rows._apply_effects(partner)
        return rows

    def _apply_effects(self, partner):
        """Keep the app in step with consent: no video consent = nothing shown to employers."""
        for row in self.filtered(lambda r: r.purpose == 'marketing'):
            partner.sudo().jabjob_marketing_ok = row.granted
        Candidate = self.env['jabjob.candidate'].sudo().with_context(active_test=False)
        for row in self.filtered(lambda r: r.purpose == 'video'):
            for cand in Candidate.search([('partner_id', '=', partner.id)]):
                if row.granted:
                    if not cand.consent_date:
                        cand.consent_date = row.date
                else:
                    cand.consent_date = False
                    cand.video_ids.filtered(lambda v: v.state == 'published').write({'state': 'uploaded'})
                    cand.skill_card_public = False

    @api.model
    def latest(self, partner):
        """purpose -> the newest row for this person."""
        out = {}
        for row in self.sudo().search([('partner_id', '=', partner.id)], order='date desc, id desc'):
            out.setdefault(row.purpose, row)
        return out

    @api.model
    def missing(self, partner, role):
        """Required consents this person has not given for the current policy version."""
        if role not in REQUIRED:
            return []
        latest = self.latest(partner)
        return [p for p in REQUIRED[role]
                if p not in latest or not latest[p].granted or latest[p].version != POLICY_VERSION]

    @api.model
    def has(self, partner, purpose):
        row = self.latest(partner).get(purpose)
        return bool(row and row.granted)

    @api.model
    def summary(self, partner, role):
        latest = self.latest(partner)
        names = dict(PURPOSES)
        purposes = list(REQUIRED.get(role, ())) + list(OPTIONAL)
        return [{
            'purpose': p, 'name': names[p], 'required': p in REQUIRED.get(role, ()),
            'granted': bool(latest.get(p) and latest[p].granted),
            'date': fields.Datetime.to_string(latest[p].date) if latest.get(p) else None,
            'version': latest[p].version if latest.get(p) else None,
        } for p in purposes]


class JabjobDataRequest(models.Model):
    _name = 'jabjob.data.request'
    _description = 'Personal data request (PDPL)'
    _order = 'received desc, id desc'

    name = fields.Char(compute='_compute_name', store=True)
    partner_id = fields.Many2one('res.partner', string='Person', index=True, ondelete='set null')
    contact = fields.Char(help='Phone or email the request came from, when not made in the app.')
    kind = fields.Selection([('access', 'Copy of my data'), ('correct', 'Correct my data'),
                             ('delete', 'Delete my account / data'), ('object', 'Object to or limit processing'),
                             ('withdraw', 'Withdraw consent'), ('complaint', 'Complaint')], required=True)
    channel = fields.Selection([('app', 'In the app'), ('email', 'Email'), ('whatsapp', 'WhatsApp'),
                                ('other', 'Other')], default='app', required=True)
    state = fields.Selection([('new', 'To do'), ('done', 'Done'), ('refused', 'Refused (reason in notes)')],
                             default='new', required=True, index=True)
    received = fields.Datetime(default=fields.Datetime.now, required=True)
    due = fields.Date(compute='_compute_due', store=True,
                      help='Answer by this day. Days are set in jabjob.privacy.response_days.')
    done_date = fields.Datetime(readonly=True)
    handled_by = fields.Many2one('res.users', readonly=True)
    notes = fields.Text()
    overdue = fields.Boolean(compute='_compute_overdue', search='_search_overdue')

    @api.depends('kind', 'partner_id', 'contact')
    def _compute_name(self):
        kinds = dict(self._fields['kind'].selection)
        for r in self:
            r.name = f"{kinds.get(r.kind, '')} - {r.partner_id.name or r.contact or ''}".strip(' -')

    @api.depends('received')
    def _compute_due(self):
        days = int(self.env['ir.config_parameter'].sudo().get_param('jabjob.privacy.response_days', 6))
        for r in self:
            r.due = _add_working_days(fields.Datetime.to_datetime(r.received).date(), days) if r.received else False

    def _compute_overdue(self):
        today = fields.Date.today()
        for r in self:
            r.overdue = r.state == 'new' and r.due and r.due < today

    def _search_overdue(self, operator, value):
        dom = [('state', '=', 'new'), ('due', '<', fields.Date.today())]
        if (operator == '=') == bool(value):
            return dom
        return ['|', ('state', '!=', 'new'), ('due', '>=', fields.Date.today())]

    def action_done(self):
        self.write({'state': 'done', 'done_date': fields.Datetime.now(), 'handled_by': self.env.user.id})

    @api.model
    def log_done(self, partner, kind, notes=''):
        """A request the app carried out at once (download, delete, withdraw)."""
        return self.sudo().create({'partner_id': partner.id, 'kind': kind, 'channel': 'app', 'state': 'done',
                                   'done_date': fields.Datetime.now(), 'notes': notes or False})


def _add_working_days(start, days):
    """Egyptian working week: Friday and Saturday off. Public holidays are not counted."""
    day = start
    left = days
    while left > 0:
        day += timedelta(days=1)
        if day.weekday() not in (4, 5):
            left -= 1
    return day


# Default retention periods in days (system parameter jabjob.retention.<key> overrides).
RETENTION_DEFAULTS = {
    'inactive_account_days': 730,   # no sign-in or app use for 2 years: account deleted (warned 30 days before)
    'reply_video_days': 365,        # video answers: deleted 1 year after the job closed
    'otp_days': 7,                  # sign-in codes and the IP that asked for them
    'cv_invite_days': 90,           # name and email of people invited from an employer's CVs
    'message_log_days': 180,        # copies of WhatsApp/SMS messages sent
    'event_days': 400,              # app analytics events
    'consent_after_account_days': 1825,  # consent and request records kept 5 years after an account ends
}


class JabjobRetention(models.AbstractModel):
    _name = 'jabjob.retention'
    _description = 'Data retention clean-up (PDPL)'

    def _days(self, key):
        raw = self.env['ir.config_parameter'].sudo().get_param(f'jabjob.retention.{key}')
        try:
            return int(raw) if raw else RETENTION_DEFAULTS[key]
        except ValueError:
            return RETENTION_DEFAULTS[key]

    @api.model
    def _cron_run(self, commit=True):
        done = {}
        for step in ('_clean_otp', '_clean_message_log', '_clean_events', '_clean_reply_videos', '_clean_cv_invites',
                     '_clean_inactive_accounts', '_clean_old_records'):
            try:
                with self.env.cr.savepoint():
                    done[step] = getattr(self, step)()
                if commit:
                    self.env.cr.commit()
            except Exception:
                _logger.exception('Retention step %s failed', step)
        _logger.info('JabJob retention clean-up: %s', done)
        return done

    def _before(self, key):
        return fields.Datetime.now() - timedelta(days=self._days(key))

    def _clean_otp(self):
        rows = self.env['jabjob.otp'].sudo().search([('create_date', '<', self._before('otp_days'))])
        n = len(rows)
        rows.unlink()
        return n

    def _clean_message_log(self):
        rows = self.env['jabjob.notification'].sudo().search(
            [('create_date', '<', self._before('message_log_days')), ('state', '!=', 'queued')])
        n = len(rows)
        rows.unlink()
        return n

    def _clean_events(self):
        self.env['jabjob.event'].sudo()._gc_old_events(days=self._days('event_days'))
        return True

    def _clean_cv_invites(self):
        return self.env['jabjob.cv.invite'].sudo().clean_old(self._days('cv_invite_days'))

    def _clean_reply_videos(self):
        """Video answers and interview recordings live only as long as the hiring they were for (plus a year)."""
        cutoff = self._before('reply_video_days')
        videos = self.env['jabjob.video'].sudo().with_context(active_test=False).search([
            ('kind', 'in', ('reply', 'interview')), ('state', '!=', 'deleted'), ('create_date', '<', cutoff),
            '|', ('applicant_id', '=', False),
            '|', ('applicant_id.job_id.jabjob_state', '=', 'closed'), ('applicant_id.active', '=', False),
        ])
        videos = videos.filtered(lambda v: not v.applicant_id or v.applicant_id.write_date < cutoff)
        videos.action_delete()
        return len(videos)

    def _clean_inactive_accounts(self):
        """Warn people who have not used JabJob for (period - 30 days); delete after the period."""
        period = self._days('inactive_account_days')
        now = fields.Datetime.now()
        Partner = self.env['res.partner'].sudo()
        base = [('jabjob_role', 'in', ('candidate', 'employer')), ('user_ids', '!=', False),
                ('user_ids.share', '=', True)]
        # Not seen since: last app use, or the account's creation for people never seen since.
        warn = Partner.search(base + [('jabjob_retention_warned', '=', False),
                                      ('jabjob_last_active', '<', now - timedelta(days=period - 30))])
        for p in warn:
            p.jabjob_retention_warned = now
            body = ('حسابك على JabJob ما اتستخدمش من مدة طويلة. هيتمسح هو وفيديوهاتك بعد 30 يوم إلا لو فتحت التطبيق.'
                    if p.jabjob_lang == 'ar' else
                    'Your JabJob account has not been used for a long time. It and your videos will be deleted '
                    'in 30 days unless you open the app.')
            try:
                self.env['jabjob.notification'].sudo().notify(p, 'retention_warning', body)
            except Exception:
                _logger.exception('Could not send the retention warning to partner %s', p.id)
        gone = Partner.search(base + [('jabjob_retention_warned', '!=', False),
                                      ('jabjob_retention_warned', '<', now - timedelta(days=30)),
                                      ('jabjob_last_active', '<', now - timedelta(days=period - 30))])
        users = gone.mapped('user_ids').filtered(lambda u: u.share)
        for user in users:
            self.env['jabjob.data.request'].sudo().create({
                'partner_id': user.partner_id.id, 'kind': 'delete', 'channel': 'other', 'state': 'done',
                'done_date': now, 'notes': f'Deleted by the retention rule: not used for {period} days.'})
            user.jabjob_delete_account()
        return {'warned': len(warn), 'deleted': len(users)}

    def _clean_old_records(self):
        cutoff = self._before('consent_after_account_days')
        Consent = self.env['jabjob.consent'].sudo().with_context(jabjob_consent_gc=True)
        old = Consent.search([('date', '<', cutoff), '|', ('partner_id', '=', False),
                              ('partner_id.active', '=', False)])
        old = old.filtered(lambda c: not c.partner_id or c.partner_id.write_date < cutoff)
        n = len(old)
        old.unlink()
        reqs = self.env['jabjob.data.request'].sudo().search([('received', '<', cutoff), ('state', '!=', 'new')])
        reqs = reqs.filtered(lambda r: not r.partner_id or not r.partner_id.active)
        reqs.unlink()
        return n
