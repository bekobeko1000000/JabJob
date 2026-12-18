"""Live video interviews inside JabJob.

The call is peer to peer (WebRTC): video and sound go straight between the interviewer's and the
candidate's browsers, encrypted end to end by WebRTC (DTLS-SRTP). The server only passes the
short connection messages (offer, answer, network candidates) and, when a direct path is not
possible, a TURN relay forwards the still-encrypted packets.

The candidate needs nothing: a link opens the call in the browser (or the app), no account, no
install, no download, and nothing is kept on their phone. Only the interviewer's side records,
transcribes and gets AI help. The candidate is told the call is recorded before joining.

After the call the interviewer gets a summary and evaluation (hints), gives their own scores
(jabjob.scorecard) and sends the "interview pack" (profile, recording, transcript, summary,
scores) to a manager with a private link.
"""
import json
import logging
import os
import re
import secrets
import urllib.request
import uuid
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..services import ai, interview_ai, links, texts

_logger = logging.getLogger(__name__)

PUBLIC_STUN = [{'urls': ['stun:stun.cloudflare.com:3478', 'stun:stun.l.google.com:19302']}]
SIGNAL_KINDS = ('offer', 'answer', 'ice', 'bye', 'hello', 'state')
MAX_TRANSCRIPT_ROWS = 3000
REPORT_DAYS = 30


def ice_servers(env, user_tag=''):
    """STUN/TURN servers for RTCPeerConnection.

    * Cloudflare TURN (``JABJOB_TURN_CF_KEY_ID`` + ``JABJOB_TURN_CF_KEY_TOKEN``): short-lived
      credentials per call. Works on mobile networks that block direct connections.
    * Own coturn (``JABJOB_TURN_URLS`` comma separated + ``JABJOB_TURN_SECRET``, coturn
      ``use-auth-secret``): time-limited username/password made here.
    * Neither: public STUN only, which connects most calls but not all.
    """
    key_id = os.environ.get('JABJOB_TURN_CF_KEY_ID')
    key_token = os.environ.get('JABJOB_TURN_CF_KEY_TOKEN')
    if key_id and key_token:
        try:
            payload = {'ttl': 4 * 3600}
            if user_tag:
                payload['customIdentifier'] = re.sub(r'[^A-Za-z0-9_-]', '', user_tag)[:32]
            req = urllib.request.Request(
                f'https://rtc.live.cloudflare.com/v1/turn/keys/{key_id}/credentials/generate-ice-servers',
                data=json.dumps(payload).encode(),
                headers={'Authorization': f'Bearer {key_token}', 'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=8) as resp:  # noqa: S310
                servers = json.loads(resp.read()).get('iceServers')
            if servers:
                return servers
        except Exception:
            _logger.exception('Cloudflare TURN credentials failed; using STUN only')
    urls = [u.strip() for u in (os.environ.get('JABJOB_TURN_URLS') or '').split(',') if u.strip()]
    secret = os.environ.get('JABJOB_TURN_SECRET')
    if urls and secret:
        import base64
        import hashlib
        import hmac
        import time
        username = f'{int(time.time()) + 4 * 3600}:{user_tag or "jabjob"}'
        credential = base64.b64encode(hmac.new(secret.encode(), username.encode(), hashlib.sha1).digest()).decode()
        return PUBLIC_STUN + [{'urls': urls, 'username': username, 'credential': credential}]
    return PUBLIC_STUN


def turn_configured():
    return bool((os.environ.get('JABJOB_TURN_CF_KEY_ID') and os.environ.get('JABJOB_TURN_CF_KEY_TOKEN'))
                or (os.environ.get('JABJOB_TURN_URLS') and os.environ.get('JABJOB_TURN_SECRET')))


def rooms_enabled():
    """In-app interview rooms are on unless JABJOB_INTERVIEW_ROOMS=0 (then video slots use Jitsi)."""
    return (os.environ.get('JABJOB_INTERVIEW_ROOMS') or '1') != '0'


def _loads(value, default):
    try:
        out = json.loads(value) if value else default
    except ValueError:
        return default
    return out if isinstance(out, type(default)) else default


class JabjobInterview(models.Model):
    _name = 'jabjob.interview'
    _description = 'Live video interview'
    _order = 'id desc'

    applicant_id = fields.Many2one('hr.applicant', required=True, ondelete='cascade', index=True)
    job_id = fields.Many2one('hr.job', related='applicant_id.job_id', store=True, index=True)
    org_id = fields.Many2one('res.partner', related='applicant_id.job_id.employer_id', store=True, index=True,
                             string='Company')
    slot_id = fields.Many2one('jabjob.slot', ondelete='set null')
    host_user_id = fields.Many2one('res.users', string='Interviewer', ondelete='set null')
    state = fields.Selection([('scheduled', 'Ready'), ('live', 'Live'), ('ended', 'Ended'),
                              ('cancelled', 'Cancelled')], default='scheduled', required=True, index=True)
    token = fields.Char(required=True, index=True, copy=False, default=lambda s: secrets.token_urlsafe(18),
                        help='Secret in the candidate\'s join link.')
    report_token = fields.Char(index=True, copy=False)
    report_expires = fields.Datetime()
    scheduled_at = fields.Datetime()
    started_at = fields.Datetime()
    ended_at = fields.Datetime()
    duration_seconds = fields.Integer()
    guest_seen_at = fields.Datetime(help='Last time the candidate\'s browser checked in.')
    consent_at = fields.Datetime('Candidate agreed to recording at')
    consent_ip = fields.Char()
    # interviewer side
    questions_json = fields.Text(default='[]')
    questions_source = fields.Selection([('ai', 'AI'), ('rules', 'Rules')])
    transcript_json = fields.Text(default='[]')
    live_json = fields.Text(default='{}', help='Latest AI notes, follow-ups and flags.')
    live_rows = fields.Integer(help='Transcript rows when the AI notes were last made.')
    notes = fields.Text('Interviewer notes')
    report_json = fields.Text(default='{}', help='Summary and evaluation hints.')
    video_id = fields.Many2one('jabjob.video', ondelete='set null', string='Recording')
    shared_log = fields.Text(help='Who the interview pack was sent to.')

    _token_uniq = models.Constraint('unique(token)', 'Join links must be unique.')

    # ------------------------------------------------------------------
    @api.model
    def for_applicant(self, applicant, host=None, slot=None):
        """The open interview for this applicant, or a new one."""
        found = self.sudo().search([('applicant_id', '=', applicant.id), ('state', 'in', ('scheduled', 'live'))],
                                   limit=1)
        if found:
            vals = {}
            if slot and not found.slot_id:
                vals.update(slot_id=slot.id, scheduled_at=slot.start)
            if host and not found.host_user_id:
                vals['host_user_id'] = host.id
            if vals:
                found.write(vals)
            return found
        return self.sudo().create({
            'applicant_id': applicant.id, 'slot_id': slot.id if slot else False,
            'scheduled_at': slot.start if slot else False, 'host_user_id': host.id if host else False,
        })

    def join_url(self):
        self.ensure_one()
        return f'{links.app_base(self.env)}/i/{self.token}'

    def report_url(self):
        self.ensure_one()
        return f'{links.app_base(self.env)}/r/interview/{self.report_token}' if self.report_token else None

    # -- stored JSON ---------------------------------------------------
    def questions(self):
        return _loads(self.questions_json, [])

    def transcript(self):
        return _loads(self.transcript_json, [])

    def live(self):
        return _loads(self.live_json, {})

    def report(self):
        return _loads(self.report_json, {})

    def set_questions(self, items):
        clean = []
        for q in (items or [])[:30]:
            if not isinstance(q, dict) or not str(q.get('text') or '').strip():
                continue
            rating = q.get('rating')
            clean.append({
                'id': str(q.get('id') or uuid.uuid4().hex[:8])[:16],
                'text': str(q['text']).strip()[:500],
                'why': str(q.get('why') or '')[:300],
                'area': q.get('area') if q.get('area') in interview_ai.CRITERIA else 'skills',
                'source': 'own' if q.get('source') == 'own' else 'ai',
                'asked': bool(q.get('asked')),
                'asked_at': int(q['asked_at']) if isinstance(q.get('asked_at'), (int, float)) else None,
                'note': str(q.get('note') or '')[:1000],
                'rating': int(rating) if isinstance(rating, int) and 1 <= rating <= 5 else None,
            })
        self.questions_json = json.dumps(clean, ensure_ascii=False)
        return clean

    # -- before the call -----------------------------------------------
    def generate_questions(self, lang='en'):
        self.ensure_one()
        made, source = interview_ai.generate_questions(self, lang=lang)
        own = [q for q in self.questions() if q.get('source') == 'own' or q.get('asked') or q.get('note')]
        known = {q['text'] for q in own}
        fresh = [dict(q, source='ai') for q in made if q['text'] not in known]
        self.questions_source = source
        return self.set_questions(own + fresh)

    # -- the call ------------------------------------------------------
    def start(self, user):
        self.ensure_one()
        if self.state in ('ended', 'cancelled'):
            raise UserError('This interview has ended. Start a new one from the candidate.')
        vals = {'host_user_id': user.id}
        if self.state == 'scheduled':
            vals.update(state='live', started_at=fields.Datetime.now())
        self.write(vals)

    def end(self):
        self.ensure_one()
        if self.state != 'live':
            if self.state == 'scheduled':
                self.state = 'cancelled'
            return
        now = fields.Datetime.now()
        self.write({'state': 'ended', 'ended_at': now,
                    'duration_seconds': int((now - (self.started_at or now)).total_seconds())})
        self.post_signal('host', 'bye', '{}')
        self.env['jabjob.interview.signal'].sudo().search([('interview_id', '=', self.id),
                                                           ('kind', '!=', 'bye')]).unlink()

    def guest_consent(self, ip=None):
        self.ensure_one()
        if not self.consent_at:
            self.write({'consent_at': fields.Datetime.now(), 'consent_ip': (ip or '')[:64]})

    def post_signal(self, side, kind, payload):
        self.ensure_one()
        if kind not in SIGNAL_KINDS or side not in ('host', 'guest'):
            raise UserError('Unknown signal.')
        if len(payload or '') > 60000:
            raise UserError('Signal too large.')
        return self.env['jabjob.interview.signal'].sudo().create(
            {'interview_id': self.id, 'side': side, 'kind': kind, 'payload': payload or '{}'})

    def signals_for(self, side, after=0):
        """Messages from the other side, newer than ``after``."""
        self.ensure_one()
        other = 'guest' if side == 'host' else 'host'
        rows = self.env['jabjob.interview.signal'].sudo().search(
            [('interview_id', '=', self.id), ('side', '=', other), ('id', '>', int(after or 0))], order='id', limit=200)
        return [{'id': r.id, 'kind': r.kind, 'payload': r.payload} for r in rows]

    def add_transcript(self, who, at, text):
        self.ensure_one()
        text = ' '.join((text or '').split())[:4000]
        if not text:
            return []
        rows = self.transcript()
        row = {'t': max(0, int(at or 0)), 'who': 'interviewer' if who == 'interviewer' else 'candidate', 'text': text}
        rows.append(row)
        rows.sort(key=lambda r: r['t'])
        self.transcript_json = json.dumps(rows[-MAX_TRANSCRIPT_ROWS:], ensure_ascii=False)
        return [row]

    def refresh_live(self, lang='en', force=False):
        """New AI notes once enough new speech came in (every ~4 transcript rows), or on request."""
        self.ensure_one()
        rows = self.transcript()
        if not force and len(rows) - (self.live_rows or 0) < 4:
            return self.live()
        out = interview_ai.live_hints(self, rows, self.questions(), lang=lang)
        if out is None:
            return self.live()
        if out.get('covered'):
            qs = self.questions()
            for i in out['covered']:
                if 0 <= i < len(qs):
                    qs[i]['covered'] = True
            self.questions_json = json.dumps(qs, ensure_ascii=False)
        self.write({'live_json': json.dumps(out, ensure_ascii=False), 'live_rows': len(rows)})
        return out

    # -- after the call ------------------------------------------------
    def make_report(self, lang='en'):
        self.ensure_one()
        out = interview_ai.summarize(self, self.transcript(), self.questions(), notes=self.notes or '', lang=lang)
        self.report_json = json.dumps(out, ensure_ascii=False)
        return out

    def ensure_report_link(self):
        self.ensure_one()
        if not self.report_token or (self.report_expires and self.report_expires < fields.Datetime.now()):
            self.report_token = secrets.token_urlsafe(24)
        self.report_expires = fields.Datetime.now() + timedelta(days=REPORT_DAYS)
        return self.report_url()

    def share(self, sender, users=None, emails=None, note=''):
        """Send the interview pack to team members (bell + push + email) and/or email addresses."""
        self.ensure_one()
        from ..services import email as mailer
        url = self.ensure_report_link()
        path = f'/r/interview/{self.report_token}'
        app = self.applicant_id
        who = app.partner_name or ''
        title = texts.text('ttl_interview_pack', 'en')
        sent = []
        note = (note or '').strip()[:500]
        if users:
            body_fn = lambda lg: texts.text('interview_pack', lg, sender=sender.name, name=who, job=app.job_id.name)  # noqa: E731
            for user in users:
                lang = texts.lang_of(user.partner_id)
                self.env['jabjob.inbox'].post(
                    user, 'interview_pack', body_fn(lang) + (f'\n“{note}”' if note else ''),
                    link=f'/employer/interviews/{self.id}', applicant=app, push=True)
                partner = user.partner_id
                if partner.email and partner.jabjob_email_verified:
                    mailer.send(self.env, partner.email, texts.text('ttl_interview_pack', lang),
                                body_fn(lang) + (f'\n\n“{note}”' if note else ''), link=path,
                                button=texts.text('interview_pack_open', lang))
                sent.append(user.name)
        for address in emails or []:
            ok = mailer.send(self.env, address, f'{title}: {who} - {app.job_id.name}',
                             texts.text('interview_pack', 'en', sender=sender.name, name=who, job=app.job_id.name)
                             + (f'\n\n“{note}”' if note else ''), link=path,
                             button=texts.text('interview_pack_open', 'en'))
            sent.append(address + ('' if ok else ' (email not set up)'))
        stamp = fields.Datetime.to_string(fields.Datetime.now())
        self.shared_log = ((self.shared_log or '') + f'{stamp} {sender.name}: {", ".join(sent)}\n')[-4000:]
        return url, sent

    # -- API -----------------------------------------------------------
    def _video_api(self, report_token=None):
        v = self.video_id
        if not v or v.state == 'deleted':
            return None
        data = v.to_api()
        if report_token and v.storage_backend != 's3':
            data['play_url'] = f'/api/jabjob/videos/{v.id}/stream?rt={report_token}' if data['play_url'] else None
            data['thumb_url'] = None
        return data

    def to_api_host(self):
        self.ensure_one()
        from ..controllers.employer import _with_contact
        app = self.applicant_id
        return {
            'id': self.id,
            'state': self.state,
            'join_url': self.join_url(),
            'scheduled_at': fields.Datetime.to_string(self.scheduled_at) if self.scheduled_at else None,
            'started_at': fields.Datetime.to_string(self.started_at) if self.started_at else None,
            'ended_at': fields.Datetime.to_string(self.ended_at) if self.ended_at else None,
            'duration_seconds': self.duration_seconds,
            'guest_online': bool(self.guest_seen_at and self.guest_seen_at > fields.Datetime.now() - timedelta(seconds=20)),
            'guest_agreed': bool(self.consent_at),
            'host': self.host_user_id.name or None,
            'questions': self.questions(),
            'questions_source': self.questions_source or None,
            'transcript': self.transcript(),
            'live': self.live(),
            'notes': self.notes or '',
            'report': self.report(),
            'recording': self._video_api(),
            'report_url': self.report_url() if self.report_expires and self.report_expires > fields.Datetime.now() else None,
            'shared_log': self.shared_log or '',
            'applicant': _with_contact(app, app.to_api_employer()),
            'job': {'id': app.job_id.id, 'title': app.job_id.name},
            'stt': ai.stt_enabled(self.env),
            'ai': bool(ai._claude_key(self.env)),
            'turn': turn_configured(),
        }

    def to_api_guest(self):
        """What the candidate's page shows: no AI, no notes, nothing from the interviewer's side."""
        self.ensure_one()
        job = self.job_id
        return {
            'state': self.state,
            'job': job.name,
            'company': None if job.confidential else job.employer_id.name,
            'interviewer': (self.host_user_id.name or '').split(' ')[0] or None,
            'scheduled_at': fields.Datetime.to_string(self.scheduled_at) if self.scheduled_at else None,
            'name': (self.applicant_id.partner_name or '').split(' ')[0],
            'agreed': bool(self.consent_at),
        }

    def to_api_report(self):
        """The manager's interview pack: the candidate's profile instead of a CV, the recording,
        transcript, summary and the team's scores."""
        self.ensure_one()
        app = self.applicant_id
        cand = app.jabjob_candidate_id
        card = cand and self.env['jabjob.candidate'].card_for_employer(cand, app.job_id) or None
        return {
            'id': self.id,
            'job': {'title': app.job_id.name, 'company': app.job_id.employer_id.name},
            'candidate': card,
            'name': app.partner_name,
            'interviewer': self.host_user_id.name or None,
            'date': fields.Datetime.to_string(self.started_at or self.create_date),
            'duration_seconds': self.duration_seconds,
            'questions': [q for q in self.questions() if q.get('asked') or q.get('note') or q.get('rating')],
            'transcript': self.transcript(),
            'notes': self.notes or '',
            'report': self.report(),
            'recording': self._video_api(report_token=self.report_token),
            'scorecards': app.scorecard_ids.to_api(),
            'score_summary': self.env['jabjob.scorecard'].summary(app.scorecard_ids),
            'expires': fields.Datetime.to_string(self.report_expires) if self.report_expires else None,
        }

    @api.model
    def _cron_close_stale(self):
        """Interviews left 'live' (tab closed, phone died) end after 4 hours; old signals go."""
        old = fields.Datetime.now() - timedelta(hours=4)
        for itv in self.sudo().search([('state', '=', 'live'), ('started_at', '<', old)]):
            itv.end()
        self.env['jabjob.interview.signal'].sudo().search(
            [('create_date', '<', fields.Datetime.now() - timedelta(hours=6))]).unlink()


class JabjobInterviewSignal(models.Model):
    """Connection messages between the two browsers (WebRTC signalling). Short-lived."""
    _name = 'jabjob.interview.signal'
    _description = 'Interview connection message'
    _order = 'id'

    interview_id = fields.Many2one('jabjob.interview', required=True, ondelete='cascade', index=True)
    side = fields.Selection([('host', 'Interviewer'), ('guest', 'Candidate')], required=True)
    kind = fields.Char(required=True)
    payload = fields.Text()
