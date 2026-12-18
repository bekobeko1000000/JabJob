"""Live video interviews: the interviewer's room (AI questions, live notes, recording, summary,
sending the pack to a manager), the candidate's join link (no account), and the manager's report."""
import base64
import binascii
import logging
import re
import secrets
from datetime import timedelta

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.http import request

from ..models.interview import ice_servers
from ..services import ai, texts
from .common import ApiError, api, body, employer_applicant, employer_org, reader_lang, route

_logger = logging.getLogger(__name__)

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
MAX_SPEECH_BYTES = 6 * 1024 * 1024


def _lang():
    return 'ar' if reader_lang() else 'en'


def _host_interview(itv_id):
    org = employer_org()
    itv = request.env['jabjob.interview'].sudo().browse(int(itv_id)).exists()
    if not itv or itv.org_id != org:
        raise NotFound()
    return itv


def _guest_interview(token):
    token = (token or '')[:64]
    itv = request.env['jabjob.interview'].sudo().search([('token', '=', token)], limit=1) if token else None
    if not itv or not secrets.compare_digest(itv.token, token):
        raise NotFound()
    return itv


def _send_link(itv):
    """WhatsApp (or SMS) the candidate their join link, and put it in their app inbox."""
    app = itv.applicant_id
    job = app.job_id
    lang = texts.lang_of(app.partner_id)
    employer = job.employer_id.name if job.employer_id and not job.confidential else \
        texts.text('employer_fallback_cap', lang)
    request.env['jabjob.notification'].sudo().notify(
        app.partner_id, 'interview_link',
        texts.text('interview_link', lang, employer=employer, job=job.name, url=itv.join_url()),
        applicant=app, link=f'/i/{itv.token}')


class JabjobInterviewApi(http.Controller):

    # -- interviewer -------------------------------------------------------------------
    @route('/employer/applicants/<int:app_id>/interview', methods=['POST'])
    @api
    def open_room(self, app_id):
        """Open (or reuse) the interview room for this applicant. ``send``: also send the join link."""
        app = employer_applicant(app_id)
        if app.withdrawn_date:
            raise ApiError('This candidate withdrew their application.')
        itv = request.env['jabjob.interview'].for_applicant(app, host=request.env.user)
        if body().get('send'):
            _send_link(itv)
        return {'interview': itv.to_api_host()}

    @route('/employer/applicants/<int:app_id>/interviews')
    @api
    def list_for_applicant(self, app_id):
        app = employer_applicant(app_id)
        rows = request.env['jabjob.interview'].sudo().search([('applicant_id', '=', app.id)])
        return {'interviews': [{
            'id': i.id, 'state': i.state, 'date': fields.Datetime.to_string(i.started_at or i.scheduled_at or i.create_date),
            'duration_seconds': i.duration_seconds, 'host': i.host_user_id.name or None,
            'has_report': bool(i.report().get('summary')), 'recorded': bool(i.video_id),
        } for i in rows]}

    @route('/employer/interviews/<int:itv_id>')
    @api
    def get_room(self, itv_id):
        return {'interview': _host_interview(itv_id).to_api_host()}

    @route('/employer/interviews/<int:itv_id>/send-link', methods=['POST'])
    @api
    def send_link(self, itv_id):
        itv = _host_interview(itv_id)
        if itv.state in ('ended', 'cancelled'):
            raise ApiError('This interview has ended.')
        _send_link(itv)
        return {'ok': True}

    @route('/employer/interviews/<int:itv_id>/questions/generate', methods=['POST'])
    @api
    def generate_questions(self, itv_id):
        itv = _host_interview(itv_id)
        lang = body().get('lang') if body().get('lang') in ('en', 'ar') else _lang()
        return {'questions': itv.generate_questions(lang=lang), 'source': itv.questions_source}

    @route('/employer/interviews/<int:itv_id>/questions', methods=['POST'])
    @api
    def save_questions(self, itv_id):
        itv = _host_interview(itv_id)
        items = body().get('questions')
        if not isinstance(items, list):
            raise ApiError('Expected a list of questions.')
        return {'questions': itv.set_questions(items)}

    @route('/employer/interviews/<int:itv_id>/notes', methods=['POST'])
    @api
    def save_notes(self, itv_id):
        itv = _host_interview(itv_id)
        itv.notes = str(body().get('notes') or '')[:20000]
        return {'ok': True}

    @route('/employer/interviews/<int:itv_id>/start', methods=['POST'])
    @api
    def start(self, itv_id):
        itv = _host_interview(itv_id)
        itv.start(request.env.user)
        return {'interview': itv.to_api_host()}

    @route('/employer/interviews/<int:itv_id>/end', methods=['POST'])
    @api
    def end(self, itv_id):
        itv = _host_interview(itv_id)
        itv.end()
        return {'interview': itv.to_api_host()}

    @route('/employer/interviews/<int:itv_id>/ice')
    @api
    def host_ice(self, itv_id):
        itv = _host_interview(itv_id)
        return {'ice_servers': ice_servers(request.env, f'jj{itv.id}h')}

    @route('/employer/interviews/<int:itv_id>/signals', methods=['GET', 'POST'])
    @api
    def host_signals(self, itv_id, after=0, **_kw):
        itv = _host_interview(itv_id)
        if request.httprequest.method == 'POST':
            data = body()
            itv.post_signal('host', data.get('kind'), str(data.get('payload') or '{}'))
            return {'ok': True}
        return {'signals': itv.signals_for('host', after), 'state': itv.state,
                'guest_online': bool(itv.guest_seen_at and itv.guest_seen_at > fields.Datetime.now() - timedelta(seconds=20))}

    @route('/employer/interviews/<int:itv_id>/speech', methods=['POST'])
    @api
    def speech(self, itv_id):
        """A few seconds of one side's sound (base64) or text the browser already recognised.
        Returns the new transcript rows and, now and then, fresh AI notes."""
        itv = _host_interview(itv_id)
        if itv.state != 'live':
            raise ApiError('The interview is not live.')
        data = body()
        who = 'interviewer' if data.get('who') == 'interviewer' else 'candidate'
        at = data.get('at') or 0
        text = (data.get('text') or '').strip()
        if not text and data.get('audio'):
            try:
                raw = base64.b64decode(data['audio'], validate=True)
            except (binascii.Error, ValueError) as exc:
                raise ApiError('Bad audio.') from exc
            if len(raw) > MAX_SPEECH_BYTES:
                raise ApiError('Audio piece too large.')
            mime = str(data.get('mime') or 'audio/webm').split(';')[0]
            try:
                text, _segments = ai.transcribe_bytes(request.env, raw, mime=mime,
                                                      filename='speech.' + ('mp4' if 'mp4' in mime else 'webm'))
            except Exception:
                _logger.exception('Interview speech to text failed')
                text = None
            text = (text or '').strip()
        rows = itv.add_transcript(who, at, text) if text else []
        live = itv.refresh_live(lang=_lang()) if rows else None
        return {'rows': rows, 'live': live}

    @route('/employer/interviews/<int:itv_id>/live', methods=['POST'])
    @api
    def live(self, itv_id):
        itv = _host_interview(itv_id)
        return {'live': itv.refresh_live(lang=_lang(), force=True), 'questions': itv.questions()}

    @route('/employer/interviews/<int:itv_id>/recording', methods=['POST'])
    @api
    def recording(self, itv_id):
        """Where the interviewer's browser uploads the recording (both sides, one file)."""
        itv = _host_interview(itv_id)
        mime = str(body().get('mime') or 'video/webm').split(';')[0]
        if mime not in ('video/webm', 'video/mp4'):
            mime = 'video/webm'
        video = itv.video_id
        if not video or video.state == 'deleted':
            video = request.env['jabjob.video'].sudo().create({
                'kind': 'interview', 'applicant_id': itv.applicant_id.id, 'mime_type': mime,
                'storage_key': f'interview/{itv.applicant_id.id}/{secrets.token_hex(16)}.'
                               + ('mp4' if mime.endswith('mp4') else 'webm'),
            })
            itv.video_id = video
        return {'video_id': video.id, 'upload': video.upload_instructions()}

    @route('/employer/interviews/<int:itv_id>/recording/done', methods=['POST'])
    @api
    def recording_done(self, itv_id):
        itv = _host_interview(itv_id)
        if not itv.video_id:
            raise ApiError('No recording started.')
        duration = body().get('duration')
        itv.video_id.mark_uploaded(duration=float(duration) if isinstance(duration, (int, float)) else None)
        return {'interview': itv.to_api_host()}

    @route('/employer/interviews/<int:itv_id>/report', methods=['POST'])
    @api
    def make_report(self, itv_id):
        itv = _host_interview(itv_id)
        if itv.state not in ('ended', 'live'):
            raise ApiError('Run the interview first.')
        data = body()
        if 'notes' in data:
            itv.notes = str(data.get('notes') or '')[:20000]
        itv.make_report(lang=data.get('lang') if data.get('lang') in ('en', 'ar') else _lang())
        return {'interview': itv.to_api_host()}

    @route('/employer/interviews/<int:itv_id>/share', methods=['POST'])
    @api
    def share(self, itv_id):
        """Send the interview pack to team members and/or managers by email."""
        itv = _host_interview(itv_id)
        data = body()
        org = itv.org_id
        users = request.env['res.users'].sudo()
        for pid in data.get('member_ids') or []:  # team members as listed by /employer/team (partners)
            partner = request.env['res.partner'].sudo().browse(int(pid)).exists()
            user = partner.user_ids[:1] if partner else None
            if user and partner.commercial_partner_id == org and user != request.env.user:
                users |= user
        emails = []
        for value in data.get('emails') or []:
            value = str(value).strip().lower()
            if value:
                if not EMAIL_RE.match(value) or len(value) > 120:
                    raise ApiError(f'"{value}" is not an email address.')
                emails.append(value)
        if not users and not emails and not data.get('link_only'):
            raise ApiError('Choose a team member or type an email.')
        url, sent = itv.share(request.env.user, users=users, emails=emails[:10], note=data.get('note'))
        return {'url': url, 'sent': sent, 'interview': itv.to_api_host()}

    # -- candidate (no account needed) ----------------------------------------------------
    @route('/public/interview/<string:token>', auth='public')
    @api
    def guest_get(self, token):
        return {'interview': _guest_interview(token).to_api_guest()}

    @route('/public/interview/<string:token>/join', methods=['POST'], auth='public')
    @api
    def guest_join(self, token):
        itv = _guest_interview(token)
        if itv.state in ('ended', 'cancelled'):
            raise ApiError('This interview has ended.', 410, 'ended')
        if not body().get('agree'):
            raise ApiError('Please agree to the recording first.')
        itv.guest_consent(request.httprequest.remote_addr)
        return {'interview': itv.to_api_guest()}

    @route('/public/interview/<string:token>/ice', auth='public')
    @api
    def guest_ice(self, token):
        itv = _guest_interview(token)
        if itv.state in ('ended', 'cancelled') or not itv.consent_at:
            raise ApiError('This interview is not open.', 410, 'ended')
        return {'ice_servers': ice_servers(request.env, f'jj{itv.id}g')}

    @route('/public/interview/<string:token>/signals', methods=['GET', 'POST'], auth='public')
    @api
    def guest_signals(self, token, after=0, **_kw):
        itv = _guest_interview(token)
        if not itv.consent_at:
            raise ApiError('Please agree to the recording first.', 403, 'consent')
        now = fields.Datetime.now()
        if not itv.guest_seen_at or itv.guest_seen_at < now - timedelta(seconds=5):
            itv.guest_seen_at = now
        if request.httprequest.method == 'POST':
            if itv.state in ('ended', 'cancelled'):
                raise ApiError('This interview has ended.', 410, 'ended')
            data = body()
            itv.post_signal('guest', data.get('kind'), str(data.get('payload') or '{}'))
            return {'ok': True}
        return {'signals': itv.signals_for('guest', after), 'state': itv.state}

    # -- manager's interview pack ---------------------------------------------------------
    @route('/public/interview-report/<string:token>', auth='public')
    @api
    def report(self, token):
        token = (token or '')[:64]
        itv = request.env['jabjob.interview'].sudo().search([('report_token', '=', token)], limit=1) if token else None
        if not itv or not secrets.compare_digest(itv.report_token, token) or \
                not itv.report_expires or itv.report_expires < fields.Datetime.now():
            raise NotFound()
        return {'report': itv.to_api_report()}
