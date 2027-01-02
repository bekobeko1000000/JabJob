"""Privacy endpoints (Egypt PDPL): consents, a copy of your data, and requests to the team."""
import datetime

from odoo import fields, http
from odoo.http import request

from ..models.privacy import CONSENT_TEXTS, OPTIONAL, POLICY_VERSION, REQUIRED
from .common import ApiError, api, body, current_role, route

# Never part of an export: internal keys, secrets and bookkeeping.
SKIP_FIELDS = {
    'id', 'create_uid', 'write_uid', '__last_update', 'display_name', 'storage_key', 'thumb_key', 'original_key',
    'code_hash', 'token', 'attachment_id', 'thumb_attachment_id', 'provider_ref', 'gateway', 'retryable',
    'storage_backend', 'last_partner_id', 'access_token',
}


def _value(field, value):
    if field.type == 'many2one':
        return value.display_name if value else None
    if field.type in ('one2many', 'many2many'):
        return [r.display_name for r in value]
    if isinstance(value, (datetime.datetime, datetime.date)):
        return fields.Datetime.to_string(value) if isinstance(value, datetime.datetime) else fields.Date.to_string(value)
    if value is False and field.type not in ('boolean',):
        return None
    return value


def export_records(records, skip=(), one2many=False):
    """Every readable field of ``records`` as plain JSON (no binaries, no internal keys)."""
    out = []
    for rec in records:
        row = {}
        for name, field in rec._fields.items():
            if name in SKIP_FIELDS or name in skip or name.startswith(('message_', 'activity_', 'website_message')):
                continue
            if field.type == 'binary' or (field.type == 'one2many' and not one2many):
                continue
            if not field.store and field.type not in ('one2many',):
                continue
            try:
                row[name] = _value(field, rec[name])
            except Exception:  # a field we may not read: leave it out rather than fail the export
                continue
        out.append(row)
    return out


def build_export(user):
    """Everything JabJob holds about this person, for the PDPL right of access."""
    env = request.env
    partner = user.partner_id.sudo()
    Candidate = env['jabjob.candidate'].sudo().with_context(active_test=False)
    cands = Candidate.search([('partner_id', '=', partner.id)])
    Video = env['jabjob.video'].sudo().with_context(active_test=False)
    Applicant = env['hr.applicant'].sudo().with_context(active_test=False)
    applications = Applicant.search([('jabjob_candidate_id', 'in', cands.ids)]) if cands else Applicant
    data = {
        'about': 'Your personal data held by JabJob, exported on request (Egypt Personal Data Protection Law). '
                 'Videos are listed with their details; to get a video file, open it in the app and save it.',
        'exported_at': fields.Datetime.to_string(fields.Datetime.now()),
        'account': {
            'name': partner.name, 'phone': partner.phone or user.login, 'email': partner.email or None,
            'role': partner.jabjob_role, 'language': partner.jabjob_lang,
            'created': fields.Datetime.to_string(user.create_date),
            'last_active': fields.Datetime.to_string(partner.jabjob_last_active) if partner.jabjob_last_active else None,
            'company': partner.parent_id.name if partner.parent_id else None,
            'team_role': partner.jabjob_team_role if partner.parent_id else None,
            'referral_code': getattr(partner, 'jabjob_ref_code', None) or None,
        },
        'consents': export_records(env['jabjob.consent'].sudo().search([('partner_id', '=', partner.id)]),
                                   skip=('partner_id', 'user_id', 'subject')),
        'privacy_requests': export_records(env['jabjob.data.request'].sudo().search(
            [('partner_id', '=', partner.id)]), skip=('partner_id', 'name', 'handled_by')),
    }
    if cands:
        data['candidate_profile'] = export_records(cands, skip=('partner_id', 'user_id'))
        data['languages'] = export_records(env['jabjob.candidate.language'].sudo().search(
            [('candidate_id', 'in', cands.ids)]), skip=('candidate_id',))
        data['work_history'] = export_records(env['jabjob.candidate.experience'].sudo().search(
            [('candidate_id', 'in', cands.ids)]), skip=('candidate_id',))
        data['education'] = export_records(env['jabjob.candidate.education'].sudo().search(
            [('candidate_id', 'in', cands.ids)]), skip=('candidate_id',))
        data['videos'] = export_records(Video.search([('candidate_id', 'in', cands.ids),
                                                      ('state', '!=', 'deleted')]), skip=('candidate_id',))
        data['applications'] = [{
            'job': a.job_id.name, 'company': a.jabjob_employer_name(),
            'stage': a.stage_id.name, 'applied': fields.Datetime.to_string(a.create_date),
            'active': a.active,
        } for a in applications]
        data['video_interviews'] = [{
            'job': i.job_id.name, 'date': fields.Datetime.to_string(i.started_at or i.create_date),
            'duration_seconds': i.duration_seconds, 'agreed_to_recording': fields.Datetime.to_string(i.consent_at)
            if i.consent_at else None, 'recorded': bool(i.video_id), 'transcript': i.transcript(),
        } for i in env['jabjob.interview'].sudo().search([('applicant_id', 'in', applications.ids or [0])])]
        data['invitations_from_your_cv'] = export_records(env['jabjob.cv.invite'].sudo().search(
            [('applicant_id', 'in', applications.ids or [0])]), skip=('user_id', 'applicant_id'))
        for key, model in (('portfolio', 'jabjob.portfolio.item'), ('saved_jobs', 'jabjob.saved.job'),
                           ('job_alerts', 'jabjob.job.alert'), ('companies_followed', 'jabjob.follow'),
                           ('invites_to_apply', 'jabjob.job.invite'), ('employers_who_viewed_you', 'jabjob.vesume.view')):
            if model in env:
                data[key] = export_records(env[model].sudo().search([('candidate_id', 'in', cands.ids)]),
                                           skip=('candidate_id', 'invited_by_id'))
        for view, row in zip(env['jabjob.vesume.view'].sudo().search([('candidate_id', 'in', cands.ids)]),
                             data.get('employers_who_viewed_you', [])):
            if view.job_id.confidential:
                row['employer_id'] = 'Confidential employer'
    data['chat_messages_you_sent'] = export_records(
        env['jabjob.message'].sudo().search([('author_id', '=', user.id)]), skip=('author_id',))
    data['in_app_notifications'] = export_records(
        env['jabjob.inbox'].sudo().search([('user_id', '=', user.id)]), skip=('user_id',))
    data['whatsapp_sms_messages'] = export_records(
        env['jabjob.notification'].sudo().search([('partner_id', '=', partner.id)]), skip=('partner_id',))
    data['phones_for_push'] = [{'platform': d.platform, 'last_seen': fields.Datetime.to_string(d.last_seen)}
                               for d in env['jabjob.push.device'].sudo().with_context(active_test=False).search(
                                   [('user_id', '=', user.id)])]
    data['app_events'] = export_records(env['jabjob.event'].sudo().search([('user_id', '=', user.id)]),
                                        skip=('user_id',))
    data['reports_you_made'] = export_records(env['jabjob.report'].sudo().search([('reporter_id', '=', user.id)]),
                                              skip=('reporter_id', 'reviewed_by'))
    data['payments'] = export_records(env['jabjob.payment'].sudo().search(
        ['|', ('user_id', '=', user.id), ('candidate_id', 'in', cands.ids or [0])]), skip=('user_id',))
    if partner.jabjob_role == 'employer' or partner.parent_id:
        data['jobs_you_created'] = [{
            'title': j.name, 'state': j.jabjob_state, 'created': fields.Datetime.to_string(j.create_date),
        } for j in env['hr.job'].sudo().with_context(active_test=False).search([('employer_user_id', '=', user.id)])]
        data['swipes'] = export_records(env['jabjob.swipe'].sudo().search([('user_id', '=', user.id)]),
                                        skip=('user_id',))
        data['scorecards'] = export_records(env['jabjob.scorecard'].sudo().search([('user_id', '=', user.id)]),
                                            skip=('user_id',))
    return data


def _client():
    req = request.httprequest
    return {'ip': req.remote_addr, 'user_agent': req.headers.get('User-Agent')}


def consent_state(partner, role):
    Consent = request.env['jabjob.consent'].sudo()
    lang = 'ar' if partner.jabjob_lang == 'ar' else 'en'
    return {
        'version': POLICY_VERSION,
        'missing': Consent.missing(partner, role),
        'consents': Consent.summary(partner, role),
        'texts': {p: CONSENT_TEXTS[p][lang] for p in CONSENT_TEXTS},
    }


def record_choices(partner, role, choices, channel, lang=None):
    """Save consent choices sent by the app (``{purpose: bool}``), only purposes that apply to this role."""
    allowed = set(REQUIRED.get(role, ())) | set(OPTIONAL)
    if role == 'candidate':
        allowed |= set(REQUIRED['employer'])
    clean = {p: bool(v) for p, v in (choices or {}).items() if p in allowed}
    if not clean:
        return request.env['jabjob.consent']
    return request.env['jabjob.consent'].sudo().record(
        partner, clean, channel=channel, lang=lang or partner.jabjob_lang, user=request.env.user, **_client())


class JabjobPrivacy(http.Controller):

    @route('/privacy/consents')
    @api
    def consents(self):
        role = current_role()
        return consent_state(request.env.user.partner_id.sudo(), role)

    @route('/privacy/consents', methods=['POST'])
    @api
    def set_consents(self):
        data = body()
        role = current_role()
        if role not in REQUIRED:
            raise ApiError('Not allowed.', 403, 'forbidden')
        partner = request.env.user.partner_id.sudo()
        choices = data.get('choices') or {}
        if not isinstance(choices, dict):
            raise ApiError('choices must be an object.')
        refused = [p for p, v in choices.items() if p in ('terms', 'transfer') and not v]
        if refused:
            raise ApiError('JabJob cannot work without this. To stop using JabJob, delete your account.', 400,
                           'consent_required')
        channel = 'update' if data.get('channel') == 'update' else 'settings'
        rows = record_choices(partner, role, choices, channel)
        Request = request.env['jabjob.data.request'].sudo()
        for row in rows.filtered(lambda r: not r.granted):
            Request.log_done(partner, 'withdraw', f'Withdrew consent: {row.purpose}')
        return consent_state(partner, role)

    @route('/privacy/export')
    @api
    def export(self):
        """The person's right of access: all their data as one JSON file."""
        if current_role() not in ('candidate', 'employer'):
            raise ApiError('Not allowed.', 403, 'forbidden')
        user = request.env.user
        data = build_export(user)
        request.env['jabjob.data.request'].sudo().log_done(user.partner_id, 'access', 'Downloaded in the app.')
        return data

    @route('/privacy/request', methods=['POST'])
    @api
    def make_request(self):
        """Ask the team to correct data, stop a use of it, or take a complaint. Answered by the due day."""
        data = body()
        kind = data.get('kind')
        if kind not in ('correct', 'object', 'complaint', 'access', 'delete'):
            raise ApiError('Unknown request.')
        details = (data.get('details') or '').strip()[:2000]
        if not details:
            raise ApiError('Please tell us what you need.')
        req = request.env['jabjob.data.request'].sudo().create({
            'partner_id': request.env.user.partner_id.id, 'kind': kind, 'channel': 'app', 'notes': details})
        return {'id': req.id, 'due': fields.Date.to_string(req.due)}
