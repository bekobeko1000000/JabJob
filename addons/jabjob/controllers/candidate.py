import base64

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.http import request

from .common import (ApiError, api, body, candidate_applicant, require_candidate, route, to_ids)
from ..services import ai


def set_photo(partner, data_url):
    """Save a profile photo or logo sent as a data: URL (JPEG/PNG/WebP); empty removes it."""
    if not data_url:
        partner.sudo().image_1920 = False
        return
    if not isinstance(data_url, str) or not data_url.startswith('data:image/') or ',' not in data_url:
        raise ApiError('Send the photo as an image.')
    raw = data_url.split(',', 1)[1]
    if len(raw) > 4 * 1024 * 1024 * 4 // 3:
        raise ApiError('The photo is too large (4 MB at most).')
    try:
        base64.b64decode(raw, validate=True)
    except ValueError as exc:
        raise ApiError('The photo could not be read.') from exc
    partner.sudo().image_1920 = raw


def profile_api(cand):
    return {
        'id': cand.id,
        'name': cand.name,
        'phone': cand.phone,
        'role_ids': cand.role_ids.ids,
        'skill_ids': cand.skill_ids.ids,
        'languages': [{'language_id': l.language_id.id, 'code': l.language_id.code, 'level': l.level,
                       'heard': l.ai_level} for l in cand.language_line_ids],
        'area_id': cand.area_id.id or None,
        'availability': cand.availability or None,
        'start_date': fields.Date.to_string(cand.start_date) if cand.start_date else None,
        'experience': cand.experience or None,
        'pay_min': cand.pay_min, 'pay_max': cand.pay_max, 'pay_period': cand.pay_period,
        'currency': cand.currency_id.name,
        'casting': {'gender': cand.gender or None, 'playing_age_min': cand.playing_age_min or None,
                    'playing_age_max': cand.playing_age_max or None, 'height_cm': cand.height_cm or None,
                    'look': cand.look or None, 'accents': cand.accents or None},
        'skill_card_url': f'/card/{cand.public_slug}',
        'skill_card_slug': cand.public_slug,
        'skill_card_public': cand.skill_card_public,
        'consent': bool(cand.consent_date),
        'headline': cand.headline or '',
        'photo_url': f'/api/jabjob/public/photo/{cand.partner_id.id}' if cand.partner_id.image_128 else None,
        'main_vesume_id': cand.main_vesume_id.id or None,
        'portfolio': cand.portfolio_ids.to_api(),
        'completeness': cand.completeness(),
    }


class JabjobCandidateApi(http.Controller):

    # -- profile and skill tags (C3) -----------------------------------
    @route('/candidate/profile')
    @api
    def profile(self):
        return profile_api(require_candidate())

    @route('/candidate/profile', methods=['PUT', 'POST'])
    @api
    def profile_update(self):
        cand = require_candidate()
        data = body()
        vals = {}
        if 'name' in data and data['name']:
            vals['name'] = data['name'].strip()
        if 'role_ids' in data:
            vals['role_ids'] = [(6, 0, request.env['jabjob.role'].sudo().browse(to_ids(data['role_ids'])).exists().ids)]
        if 'skill_ids' in data:
            vals['skill_ids'] = [(6, 0, request.env['jabjob.skill'].sudo().browse(to_ids(data['skill_ids'])).exists().ids)]
        if 'area_id' in data:
            area = request.env['jabjob.area'].sudo().browse(int(data['area_id'] or 0)).exists()
            vals['area_id'] = area.id or False
        for key in ('availability', 'experience', 'pay_period'):
            if key in data:
                vals[key] = data[key] or False
        if 'start_date' in data:
            vals['start_date'] = data['start_date'] or False
        for key in ('pay_min', 'pay_max'):
            if key in data:
                vals[key] = float(data[key] or 0)
        if 'headline' in data:
            vals['headline'] = (data['headline'] or '').strip()[:120] or False
        if 'photo' in data:
            set_photo(cand.partner_id, data['photo'])
        if 'skill_card_public' in data:
            vals['skill_card_public'] = bool(data['skill_card_public'])
        if data.get('consent') and not cand.consent_date:
            vals['consent_date'] = fields.Datetime.now()
        casting = data.get('casting') or {}
        for key in ('gender', 'look', 'accents'):
            if key in casting:
                vals[key] = casting[key] or False
        for key in ('playing_age_min', 'playing_age_max', 'height_cm'):
            if key in casting:
                vals[key] = int(casting[key] or 0)
        cand.write(vals)
        if 'languages' in data:
            Lang = request.env['jabjob.language'].sudo()
            cand.language_line_ids.unlink()
            for item in data['languages'] or []:
                lang = Lang.browse(int(item.get('language_id') or 0)).exists() or \
                    Lang.search([('code', '=', item.get('code'))], limit=1)
                if lang and item.get('level') in ('basic', 'conversational', 'fluent', 'native'):
                    request.env['jabjob.candidate.language'].sudo().create(
                        {'candidate_id': cand.id, 'language_id': lang.id, 'level': item['level']})
        return profile_api(cand)

    # -- videos (C4, C4b, C5, C7) --------------------------------------
    @route('/candidate/videos')
    @api
    def videos(self):
        cand = require_candidate()
        vids = cand.video_ids.filtered(lambda v: v.state != 'deleted')
        return {'videos': [v.to_api(for_candidate=True) for v in vids]}

    @route('/candidate/videos', methods=['POST'])
    @api
    def video_create(self):
        """Start a recording. Returns the video record and where to upload it."""
        cand = require_candidate()
        data = body()
        kind = data.get('kind')
        vals = {'candidate_id': cand.id, 'kind': kind,
                'language_code': (data.get('language_code') or 'en')[:5],
                'mime_type': (data.get('mime_type') or 'video/webm').split(';')[0]}
        if kind == 'vesume':
            role = request.env['jabjob.role'].sudo().browse(int(data.get('role_id') or 0)).exists()
            if not role:
                raise ApiError('Pick the role this Vesume is for.')
            vals.update(role_id=role.id, script=data.get('script') or False)
        elif kind == 'reply':
            _cand, app = candidate_applicant(data.get('applicant_id'))
            if app.jabjob_status != 'answer_questions':
                raise ApiError('This application is not waiting for answers.')
            if app.questions_deadline and app.questions_deadline < fields.Datetime.now():
                raise ApiError('The deadline for these questions has passed.')
            question = app.job_id.question_ids.filtered(lambda q: q.id == int(data.get('question_id') or 0))
            if not question:
                raise ApiError('Unknown question.')
            # a retake replaces the previous unsent take
            app.reply_video_ids.filtered(lambda v: v.question_id == question and not v.sent_date
                                         and v.state != 'deleted').action_delete()
            vals.update(applicant_id=app.id, question_id=question.id, question_text=question.text)
        else:
            raise ApiError('kind must be vesume or reply.')
        video = request.env['jabjob.video'].sudo().create(vals)
        return {'video': video.to_api(for_candidate=True), 'upload': video.upload_instructions()}

    def _own_video(self, video_id):
        cand = require_candidate()
        video = request.env['jabjob.video'].sudo().browse(int(video_id)).exists()
        if not video or video.candidate_id != cand or video.state == 'deleted':
            raise NotFound()
        return video

    @route('/candidate/videos/<int:video_id>/complete', methods=['POST'])
    @api
    def video_complete(self, video_id):
        video = self._own_video(video_id)
        data = body()
        if video.storage_backend == 'local' and not video.attachment_id:
            raise ApiError('Upload the video first.')
        duration = float(data.get('duration') or 0)
        if video.kind == 'reply' and duration > 95:
            raise ApiError('Answers can be up to 90 seconds.')
        if 'script' in data and video.kind == 'vesume':
            video.script = data['script'] or False
        video.mark_uploaded(duration=duration, take_count=data.get('take_count'))
        return {'video': video.to_api(for_candidate=True)}

    @route('/candidate/videos/<int:video_id>/publish', methods=['POST'])
    @api
    def video_publish(self, video_id):
        video = self._own_video(video_id)
        cand = video.candidate_id
        if not cand.consent_date:
            raise ApiError('Please accept the video consent first.', 400, 'consent_required')
        video.action_publish()
        data = body()
        if data.get('accept_skill_ids'):
            skills = request.env['jabjob.skill'].sudo().browse(to_ids(data['accept_skill_ids'])).exists()
            cand.skill_ids = [(4, s.id) for s in skills]
        if video.role_id and video.role_id not in cand.role_ids:
            cand.role_ids = [(4, video.role_id.id)]
        return {'video': video.to_api(for_candidate=True)}

    @route('/candidate/videos/<int:video_id>/delete', methods=['POST'])
    @api
    def video_delete(self, video_id):
        video = self._own_video(video_id)
        video.action_delete()
        return {'ok': True}

    @route('/candidate/script/tidy', methods=['POST'])
    @api
    def script_tidy(self):
        require_candidate()
        data = body()
        role = request.env['jabjob.role'].sudo().browse(int(data.get('role_id') or 0)).exists()
        return {'script': ai.tidy_script(request.env, data.get('script'), role or None)}

    # -- applications (C1, C6, C7, C8) ---------------------------------
    @route('/candidate/apply', methods=['POST'])
    @api
    def apply(self):
        cand = require_candidate()
        data = body()
        job = request.env['hr.job'].sudo().search(
            [('share_token', '=', data.get('share_token') or '-'), ('jabjob_state', '=', 'published')], limit=1)
        if not job:
            raise ApiError('This job is closed or the link is wrong.', 404, 'not_found')
        vesume = request.env['jabjob.video'].sudo().browse(int(data.get('vesume_id') or 0)).exists()
        if vesume and (vesume.candidate_id != cand or vesume.kind != 'vesume' or vesume.state != 'published'):
            raise ApiError('Pick one of your published Vesumes.')
        vesume = vesume or cand.vesume_for_role(job.jabjob_role_id)
        if not vesume:
            raise ApiError('Record and publish a Vesume first.', 400, 'vesume_required')
        app = request.env['jabjob.candidate'].sudo().create_application(cand, job, vesume=vesume)
        if not app.active:
            raise ApiError('You already applied to this job.')
        return {'application': app.to_api_candidate()}

    @route('/candidate/applications')
    @api
    def applications(self):
        cand = require_candidate()
        apps = request.env['hr.applicant'].sudo().with_context(active_test=False).search(
            [('jabjob_candidate_id', '=', cand.id)], order='create_date desc')
        return {'applications': [a.to_api_candidate() for a in apps]}

    @route('/candidate/applications/<int:app_id>')
    @api
    def application(self, app_id):
        _cand, app = candidate_applicant(app_id)
        return {'application': app.to_api_candidate()}

    @route('/candidate/applications/<int:app_id>/submit', methods=['POST'])
    @api
    def submit_replies(self, app_id):
        _cand, app = candidate_applicant(app_id)
        if app.jabjob_status != 'answer_questions':
            raise ApiError('Nothing to send for this application.')
        app.jabjob_submit_replies()
        return {'application': app.to_api_candidate()}

    @route('/candidate/applications/<int:app_id>/book', methods=['POST'])
    @api
    def book(self, app_id):
        _cand, app = candidate_applicant(app_id)
        slot = request.env['jabjob.slot'].sudo().browse(int(body().get('slot_id') or 0)).exists()
        if not slot:
            raise NotFound()
        app.jabjob_book_slot(slot)
        return {'application': app.to_api_candidate()}

    @route('/candidate/notifications')
    @api
    def notifications(self):
        cand = require_candidate()
        msgs = request.env['jabjob.notification'].sudo().search(
            [('partner_id', '=', cand.partner_id.id), ('kind', '!=', 'otp')], limit=30)
        return {'notifications': [{'id': m.id, 'kind': m.kind, 'body': m.body, 'read': m.read,
                                   'date': fields.Datetime.to_string(m.create_date)} for m in msgs]}
