"""Invite people whose CV the employer already has (Dec 2026).

The employer uploads CVs for a job, JabJob reads the name and email in each (services/cv.py), the
employer checks the list and sends. Each person gets one email with the job's screening link, so the
video resume and the answers arrive in the deck like everyone else's.

Privacy: the CV file is never stored, only name and email. The employer confirms these people may be
contacted. Every email has a "do not contact me" link that works for every employer on JabJob. Lists
that were never sent go after 7 days, sent ones after ``jabjob.retention.cv_invite_days``.
"""
import hashlib
import logging
import os
import secrets
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..services import cv, email as mailer, links, texts

_logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3


def per_day():
    try:
        return int(os.environ.get('JABJOB_CV_INVITES_PER_DAY') or 200)
    except ValueError:
        return 200


class JabjobCvOptout(models.Model):
    _name = 'jabjob.cv.optout'
    _description = 'Asked not to be invited by email'

    # A fingerprint, not the address: enough to honour the request, nothing to contact.
    email_hash = fields.Char(required=True, index=True, readonly=True)

    _email_hash_uniq = models.Constraint('unique(email_hash)', 'Already on the list.')

    @api.model
    def _hash(self, email):
        return hashlib.sha256(('jabjob:' + (email or '').strip().lower()).encode()).hexdigest()

    @api.model
    def blocked(self, email):
        return bool(email) and bool(self.sudo().search_count([('email_hash', '=', self._hash(email))]))

    @api.model
    def add(self, email):
        if email and not self.blocked(email):
            self.sudo().create({'email_hash': self._hash(email)})


class JabjobCvInvite(models.Model):
    _name = 'jabjob.cv.invite'
    _description = 'Email invitation to someone whose CV the employer has'
    _order = 'id desc'

    job_id = fields.Many2one('hr.job', required=True, ondelete='cascade', index=True)
    employer_id = fields.Many2one(related='job_id.employer_id', store=True, index=True)
    user_id = fields.Many2one('res.users', 'Invited by', ondelete='set null')
    name = fields.Char()
    email = fields.Char(index=True)
    several = fields.Boolean('More than one email in the CV')
    lang = fields.Selection([('en', 'English'), ('ar', 'Arabic')], default='en', required=True)
    token = fields.Char(default=lambda s: secrets.token_urlsafe(12), required=True, index=True, copy=False)
    state = fields.Selection([('draft', 'To check'), ('queued', 'Sending'), ('sent', 'Sent'), ('failed', 'Not sent'),
                              ('stopped', 'Asked not to be contacted')], default='draft', required=True, index=True)
    attempts = fields.Integer()
    allowed_date = fields.Datetime('Employer confirmed they may be contacted')
    sent_date = fields.Datetime(index=True)
    opened_date = fields.Datetime('Opened the link')
    applicant_id = fields.Many2one('hr.applicant', ondelete='set null', index=True)

    _token_uniq = models.Constraint('unique(token)', 'Invitation link must be unique.')

    # ------------------------------------------------------------------
    @api.model
    def add_cv(self, job, user, data, filename):
        """Read one CV into the list. Returns (invite, already) where already means this email was
        on the job's list. The file is not kept."""
        found = cv.read_cv(data, filename)
        if found['email']:
            same = self.search([('job_id', '=', job.id), ('email', '=', found['email'])], limit=1)
            if same:
                return same, True
        return self.create({'job_id': job.id, 'user_id': user.id, 'name': found['name'] or False,
                            'email': found['email'] or False, 'several': found['several']}), False

    def jabjob_edit(self, name, email):
        self.ensure_one()
        if self.state not in ('draft', 'failed'):
            raise UserError('This invitation was already sent.')
        clean = cv.clean_email(email)
        if (email or '').strip() and not clean:
            raise UserError('This email address does not look right.')
        if clean and self.search_count([('job_id', '=', self.job_id.id), ('email', '=', clean), ('id', '!=', self.id)]):
            raise UserError('This email is already on the list.')
        self.write({'name': ' '.join((name or '').split())[:80] or False, 'email': clean or False,
                    'several': self.several and clean == self.email})

    def jabjob_send(self, user, lang='en'):
        """Queue the emails; the cron below sends them within seconds, one by one."""
        rows = self.filtered(lambda i: i.state in ('draft', 'failed') and i.email)
        if not rows:
            raise UserError('Choose at least one person with an email.')
        job = rows.job_id
        job.ensure_one()
        if job.jabjob_state != 'published':
            raise UserError('Publish the job first.')
        if not job.question_ids:
            raise UserError('Add at least one video question to the job first.')
        if not mailer.configured():
            raise UserError('Email is not set up on the JabJob server yet, so nothing was sent.')
        # One company at a time, so two people sending together cannot pass the limit
        self.env.cr.execute('SELECT id FROM res_partner WHERE id = %s FOR UPDATE', [job.employer_id.id])
        since = fields.Datetime.now() - timedelta(days=1)
        used = self.search_count([('employer_id', '=', job.employer_id.id), '|', ('state', '=', 'queued'),
                                  ('sent_date', '>=', since)])
        if used + len(rows) > per_day():
            raise UserError(f'You can email up to {per_day()} people a day. {max(0, per_day() - used)} left today.')
        Optout = self.env['jabjob.cv.optout']
        blocked = rows.filtered(lambda i: Optout.blocked(i.email))
        blocked._forget()
        job.jabjob_ensure_screen_token()
        (rows - blocked).write({'state': 'queued', 'lang': 'ar' if lang == 'ar' else 'en', 'attempts': 0,
                                'user_id': user.id, 'allowed_date': fields.Datetime.now()})
        self.env.ref('jabjob.cron_cv_invites')._trigger()
        return rows - blocked

    def link(self):
        self.ensure_one()
        return f'{links.share_base(self.env)}/j/{self.job_id.jabjob_ensure_screen_token()}?inv={self.token}'

    def _message(self):
        """subject, text, button, footer in the person's language."""
        self.ensure_one()
        job, lang = self.job_id, self.lang
        company = (not job.confidential and job.employer_id.name) or texts.text('employer_fallback_cap', lang)
        values = {'name': self.name or '', 'company': ' '.join(company.split()), 'job': ' '.join(job.name.split()),
                  'n': len(job.question_ids)}
        hello = texts.text('cv_invite_hello' if self.name else 'cv_invite_hello_plain', lang, **values)
        return (texts.text('cv_invite_subject', lang, **values),
                hello + '\n\n' + texts.text('cv_invite_body', lang, **values),
                texts.text('cv_invite_button', lang), texts.text('cv_invite_footer', lang, **values),
                texts.text('cv_invite_stop', lang))

    def _deliver(self):
        self.ensure_one()
        subject, text, button, footer, stop = self._message()
        job = self.job_id
        reply = self.user_id.partner_id
        return mailer.send_invite(
            self.env, self.email, subject, text, self.link(), button, footer, stop,
            stop_url=mailer.app_url(f'/stop/{self.token}'),
            one_click=mailer.app_url(f'/api/jabjob/public/cv-invite/{self.token}/unsubscribe'),
            sender_name=None if job.confidential else job.employer_id.name,
            reply_to=reply.email if reply.jabjob_email_verified and not job.confidential else None,
            rtl=self.lang == 'ar')

    @api.model
    def _cron_send(self, commit=True):
        Optout = self.env['jabjob.cv.optout']
        for inv in self.search([('state', '=', 'queued')], order='id', limit=200):
            if Optout.blocked(inv.email):
                inv._forget()
            elif inv.job_id.jabjob_state != 'published':
                inv.state = 'failed'
            elif inv._deliver():
                inv.write({'state': 'sent', 'sent_date': fields.Datetime.now()})
            else:
                inv.attempts += 1
                if inv.attempts >= MAX_ATTEMPTS:
                    inv.state = 'failed'
            if commit:  # never email someone twice because a later one failed
                self.env.cr.commit()

    # ------------------------------------------------------------------
    @api.model
    def by_token(self, token):
        return self.search([('token', '=', str(token))], limit=1) if token else self.browse()

    def mark_opened(self):
        self.filtered(lambda i: not i.opened_date and i.state == 'sent').opened_date = fields.Datetime.now()

    def _forget(self):
        self.write({'state': 'stopped', 'name': False, 'email': False, 'several': False})

    def stop(self):
        """The person asked not to be contacted: no employer can invite this address again."""
        for inv in self.filtered('email'):
            email = inv.email
            self.env['jabjob.cv.optout'].add(email)
            self.search([('email', '=', email)])._forget()

    def progress(self):
        self.ensure_one()
        app = self.applicant_id
        if self.state != 'sent':
            return self.state
        if app:
            return 'started' if app.jabjob_screening_open() else 'done'
        return 'opened' if self.opened_date else 'sent'

    def to_api(self):
        return [{'id': i.id, 'name': i.name or '', 'email': i.email or '', 'several': i.several,
                 'status': i.progress(),
                 'date': fields.Datetime.to_string(i.sent_date) if i.sent_date else None} for i in self]

    @api.model
    def clean_old(self, days):
        now = fields.Datetime.now()
        old = self.search(['|', '&', ('state', 'in', ('draft', 'failed')), ('create_date', '<', now - timedelta(days=7)),
                           ('create_date', '<', now - timedelta(days=days))])
        n = len(old)
        old.unlink()
        return n
