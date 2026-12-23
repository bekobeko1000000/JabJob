import base64
import logging
import time

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.exceptions import UserError
from odoo.http import request

from .common import (ApiError, api, body, candidate_applicant, require_candidate, route, to_ids)
from ..models.catalog import (AVAILABILITY, CAREER_LEVEL, EDUCATION_LEVEL, EDUCATION_RANK, JOB_STATUS,
                              MILITARY_STATUS)
from ..services import ai

_logger = logging.getLogger(__name__)
DICTATE_MAX_BYTES = 8 * 1024 * 1024
_HITS = {}


def _limit(kind, cand_id, per_hour):
    """A small per-worker limit on paid AI calls, so one account cannot run up the bill."""
    now = time.time()
    key = (kind, cand_id)
    hits = [t for t in _HITS.get(key, []) if now - t < 3600]
    if len(hits) >= per_hour:
        raise ApiError('You have used this a lot in the last hour. Please try again a little later.', 429, 'rate_limited')
    hits.append(now)
    _HITS[key] = hits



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
        'hide_pay': cand.hide_pay,
        'career_level': cand.career_level or None,
        'years_experience': cand.years_experience or None,
        'job_titles': [t.strip() for t in (cand.job_titles or '').split(',') if t.strip()],
        'category_ids': cand.category_ids.ids,
        'job_types': [t for t in (cand.job_type_ids or '').split(',') if t],
        'workplace': cand.workplace or 'any',
        'job_status': cand.job_status,
        'education_level': cand.education_level or None,
        'experiences': cand.experience_ids.to_api(),
        'educations': cand.education_ids.to_api(),
        'birth_year': cand.birth_year or None,
        'nationality_id': cand.nationality_id.id or None,
        'military_status': cand.military_status or None,
        'driving_licence': cand.driving_licence,
        'has_car': cand.has_car,
        'clips': [v.to_api(for_candidate=True) for v in cand.video_ids.filtered(
            lambda v: v.kind == 'clip' and v.state not in ('deleted', 'draft'))],
    }


def _date(value):
    """'2024-05' or '2024-05-01' -> date string, else False."""
    value = (value or '').strip() if isinstance(value, str) else ''
    if len(value) == 7:
        value += '-01'
    try:
        return fields.Date.to_string(fields.Date.to_date(value)) if value else False
    except ValueError:
        return False


def _sync_lines(records, items, make_vals):
    """Replace a candidate's lines with ``items`` (kept by id, new ones created, the rest deleted)."""
    keep = records.browse()
    for item in items or []:
        if not isinstance(item, dict):
            continue
        vals = make_vals(item)
        if not vals:
            continue
        line = records.filtered(lambda r, i=item.get('id'): r.id == i) if item.get('id') else records.browse()
        if line:
            line.write(vals)
        else:
            line = records.create(vals)
        keep |= line
    (records - keep).unlink()


def update_background(cand, data):
    """Career interests, work history, education and personal facts (profile and Vesume pre-fill)."""
    env = request.env
    vals = {}
    if 'career_level' in data:
        vals['career_level'] = data['career_level'] if data['career_level'] in dict(CAREER_LEVEL) else False
    if 'years_experience' in data:
        vals['years_experience'] = max(0, min(int(data['years_experience'] or 0), 60))
        vals['experience'] = experience_band(vals['years_experience']) if data['years_experience'] not in (None, '') \
            else cand.experience
    if 'job_titles' in data:
        titles = data['job_titles'] if isinstance(data['job_titles'], list) else str(data['job_titles'] or '').split(',')
        vals['job_titles'] = ', '.join(t.strip()[:60] for t in titles if t and t.strip())[:500] or False
    if 'category_ids' in data:
        vals['category_ids'] = [(6, 0, env['jabjob.category'].sudo().browse(to_ids(data['category_ids'])[:3]).exists().ids)]
    if 'job_types' in data:
        vals['job_type_ids'] = ','.join(t for t in (data['job_types'] or []) if t in dict(AVAILABILITY)) or False
    if 'workplace' in data:
        vals['workplace'] = data['workplace'] if data['workplace'] in ('onsite', 'hybrid', 'remote', 'any') else 'any'
    if 'job_status' in data and data['job_status'] in dict(JOB_STATUS):
        vals['job_status'] = data['job_status']
    if 'education_level' in data:
        vals['education_level'] = data['education_level'] if data['education_level'] in dict(EDUCATION_LEVEL) else False
    if 'birth_year' in data:
        year = int(data['birth_year'] or 0)
        vals['birth_year'] = year if 1940 <= year <= fields.Date.today().year - 14 else False
    if 'nationality_id' in data:
        vals['nationality_id'] = env['res.country'].sudo().browse(int(data['nationality_id'] or 0)).exists().id or False
    if 'military_status' in data:
        vals['military_status'] = data['military_status'] if data['military_status'] in dict(MILITARY_STATUS) else False
    for key in ('driving_licence', 'has_car', 'hide_pay'):
        if key in data:
            vals[key] = bool(data[key])
    cand.write(vals)
    if 'experiences' in data:
        Exp = env['jabjob.candidate.experience'].sudo()

        def exp_vals(item):
            title = str(item.get('title') or '').strip()[:80]
            if not title:
                return None
            video = env['jabjob.video'].sudo().browse(int(item.get('video_id') or 0)).exists()
            return {'candidate_id': cand.id, 'title': title, 'company': str(item.get('company') or '').strip()[:80] or False,
                    'category_id': env['jabjob.category'].sudo().browse(int(item.get('category_id') or 0)).exists().id or False,
                    'date_start': _date(item.get('date_start')), 'is_current': bool(item.get('is_current')),
                    'date_end': False if item.get('is_current') else _date(item.get('date_end')),
                    'summary': str(item.get('summary') or '').strip()[:200] or False,
                    'video_id': video.id if video and video.candidate_id == cand else False}
        _sync_lines(cand.experience_ids.sudo() or Exp, data['experiences'], exp_vals)
    if 'educations' in data:
        Edu = env['jabjob.candidate.education'].sudo()

        def edu_vals(item):
            if item.get('level') not in dict(EDUCATION_LEVEL):
                return None
            year = int(item.get('year') or 0)
            return {'candidate_id': cand.id, 'level': item['level'],
                    'school': str(item.get('school') or '').strip()[:100] or False,
                    'field_of_study': str(item.get('field') or '').strip()[:80] or False,
                    'year': year if 1950 <= year <= fields.Date.today().year + 6 else False}
        _sync_lines(cand.education_ids.sudo() or Edu, data['educations'], edu_vals)
        if cand.education_ids and not cand.education_level:
            cand.education_level = max(cand.education_ids.mapped('level'), key=lambda l: EDUCATION_RANK[l])


def experience_band(years):
    return 'none' if years <= 0 else 'lt1' if years < 1 else '1to3' if years <= 3 else '3plus'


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
            request.env['jabjob.consent'].sudo().record(
                cand.partner_id, {'video': True}, channel='settings', user=request.env.user,
                ip=request.httprequest.remote_addr, user_agent=request.httprequest.headers.get('User-Agent'))
        casting = data.get('casting') or {}
        for key in ('gender', 'look', 'accents'):
            if key in casting:
                vals[key] = casting[key] or False
        for key in ('playing_age_min', 'playing_age_max', 'height_cm'):
            if key in casting:
                vals[key] = int(casting[key] or 0)
        cand.write(vals)
        update_background(cand, data)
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

    @route('/candidate/prefill')
    @api
    def prefill(self, video_id=None):
        """What the Vesume says, as profile suggestions the candidate ticks before saving.
        Only suggests what differs from the profile; nothing is saved here."""
        cand = require_candidate()
        vids = cand.video_ids.filtered(lambda v: v.kind == 'vesume' and v.state in ('uploaded', 'published'))
        video = vids.filtered(lambda v: v.id == int(video_id)) if video_id else vids.sorted('create_date', reverse=True)[:1]
        if not video or not video.transcript:
            return {'video_id': video.id or None, 'suggestions': {}}
        heard = ai.profile_from_transcript(request.env(su=True), video.transcript)
        env = request.env
        sug = {}
        if heard.get('headline') and not cand.headline:
            sug['headline'] = heard['headline'][:120]
        known = {t.strip().lower() for t in (cand.job_titles or '').split(',')}
        titles = [t for t in heard.get('job_titles') or [] if t and t.lower() not in known]
        if titles:
            sug['job_titles'] = titles[:3]
        if heard.get('years_experience') and heard['years_experience'] != cand.years_experience:
            sug['years_experience'] = int(heard['years_experience'])
        if heard.get('career_level') in dict(CAREER_LEVEL) and heard['career_level'] != cand.career_level:
            sug['career_level'] = heard['career_level']
        if heard.get('education_level') in dict(EDUCATION_LEVEL) and not cand.education_level:
            sug['education_level'] = heard['education_level']
        have = set(cand.language_line_ids.mapped('language_id.code'))
        langs = []
        for item in heard.get('languages') or []:
            lang = env['jabjob.language'].sudo().search([('code', '=', (item.get('code') or '').lower())], limit=1)
            if lang and lang.code not in have and item.get('level') in ('basic', 'conversational', 'fluent', 'native'):
                langs.append({'language_id': lang.id, 'code': lang.code, 'name': lang.name, 'level': item['level']})
        if langs:
            sug['languages'] = langs
        skills = env['jabjob.skill'].sudo().search([('name', 'in', heard.get('skills') or [])]) - cand.skill_ids
        if skills:
            sug['skills'] = [{'id': s.id, 'name': s.name} for s in skills]
        known_exp = {(e.title or '').lower() for e in cand.experience_ids}
        exps = [e for e in heard.get('experiences') or [] if e.get('title') and e['title'].lower() not in known_exp]
        if exps:
            sug['experiences'] = exps[:3]
        return {'video_id': video.id, 'suggestions': sug}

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
            # Recorded for a job: the job says which role it is, if it has one. Never ask the candidate.
            job, _screening = request.env['hr.job'].sudo().jabjob_by_token(data.get('job_token'))
            role = role or job.jabjob_role_id
            if not role and not job:
                raise ApiError('Pick the role this Vesume is for.')
            vals.update(role_id=role.id, script=data.get('script') or False,
                        script_ai_tidied=bool(data.get('script') and data.get('script_ai')))
        elif kind == 'reply':
            _cand, app = candidate_applicant(data.get('applicant_id'))
            if app.jabjob_questions_expired():
                raise ApiError('The time to answer has passed. The employer can give you more time.')
            if not app.jabjob_can_answer():
                raise ApiError('This application is not waiting for answers.')
            question = app.job_id.question_ids.filtered(lambda q: q.id == int(data.get('question_id') or 0))
            if not question:
                raise ApiError('Unknown question.')
            # a retake replaces the previous unsent take
            app.reply_video_ids.filtered(lambda v: v.question_id == question and not v.sent_date
                                         and v.state != 'deleted').action_delete()
            vals.update(applicant_id=app.id, question_id=question.id, question_text=question.text)
        elif kind == 'clip':
            clip_type = data.get('clip_type')
            if clip_type not in ('language', 'skill', 'experience', 'other'):
                raise ApiError('Say what the clip shows.')
            vals['clip_type'] = clip_type
            label = str(data.get('label') or '').strip()[:60]
            if clip_type == 'language':
                lang = request.env['jabjob.language'].sudo().browse(int(data.get('language_id') or 0)).exists()
                if not lang:
                    raise ApiError('Pick the language.')
                vals.update(clip_language_id=lang.id, language_code=lang.code, clip_label=label or lang.name)
            elif clip_type == 'skill':
                skill = request.env['jabjob.skill'].sudo().browse(int(data.get('skill_id') or 0)).exists()
                if not skill and not label:
                    raise ApiError('Pick or name the skill.')
                vals.update(clip_skill_id=skill.id or False, clip_label=label or skill.name)
            else:
                vals['clip_label'] = label or False
            vals['script'] = data.get('script') or False
        else:
            raise ApiError('kind must be vesume, reply or clip.')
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
        if video.kind == 'clip' and duration > 35:
            raise ApiError('Proof clips can be up to 30 seconds.')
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
        if video.kind == 'clip':
            # a newer clip for the same language / skill replaces the older one
            older = cand.video_ids.filtered(
                lambda v: v.kind == 'clip' and v.id != video.id and v.state == 'published' and v.clip_type == video.clip_type
                and ((video.clip_language_id and v.clip_language_id == video.clip_language_id)
                     or (video.clip_skill_id and v.clip_skill_id == video.clip_skill_id)))
            older.action_delete()
            if video.clip_skill_id and video.clip_skill_id not in cand.skill_ids:
                cand.skill_ids = [(4, video.clip_skill_id.id)]
            if data.get('experience_id'):
                exp = cand.experience_ids.filtered(lambda e: e.id == int(data['experience_id']))
                if exp:
                    if exp.video_id and exp.video_id != video:
                        exp.video_id.action_delete()
                    exp.video_id = video
            return {'video': video.to_api(for_candidate=True)}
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
        cand = require_candidate()
        _limit('polish', cand.id, 30)
        data = body()
        script = (data.get('script') or '')[:6000]
        role = request.env['jabjob.role'].sudo().browse(int(data.get('role_id') or 0)).exists()
        return {'script': ai.tidy_script(request.env, script, role or None, wpm=data.get('wpm') or 130)}

    @route('/candidate/script/dictate', methods=['GET', 'POST'])
    @api
    def script_dictate(self):
        """Voice notes for the Vesume script: the candidate speaks, we return the text.
        GET says whether speech to text is switched on for this server."""
        cand = require_candidate()
        if request.httprequest.method == 'GET':
            return {'enabled': ai.stt_enabled(request.env)}
        if not ai.stt_enabled(request.env):
            raise ApiError('Voice typing is not switched on yet. Please type your script.', 503, 'stt_off')
        data = body()
        try:
            audio = base64.b64decode(data.get('audio') or '', validate=True)
        except ValueError as exc:
            raise ApiError('The recording could not be read. Please try again.') from exc
        if len(audio) < 500:
            raise ApiError('The recording is empty. Check your microphone and try again.')
        if len(audio) > DICTATE_MAX_BYTES:
            raise ApiError('The recording is too long. Keep it under 3 minutes.', 413, 'too_long')
        _limit('dictate', cand.id, 20)
        mime = (data.get('mime_type') or 'audio/webm').split(';')[0][:40]
        ext = {'audio/mp4': 'm4a', 'audio/aac': 'aac', 'audio/ogg': 'ogg', 'audio/wav': 'wav'}.get(mime, 'webm')
        lang = (data.get('language_code') or '').lower()[:3] or None
        try:
            text, _segments = ai.transcribe_bytes(request.env, audio, mime, lang=lang, filename='voice.' + ext)
        except Exception as exc:
            _logger.exception('Dictation failed')
            raise ApiError('We could not turn your voice into text. Please try again.', 502, 'stt_failed') from exc
        text = (text or '').strip()
        if not text:
            raise ApiError('We could not hear any words. Speak a little louder and try again.', 400, 'no_speech')
        return {'text': text}

    # -- applications (C1, C6, C7, C8) ---------------------------------
    @route('/candidate/apply', methods=['POST'])
    @api
    def apply(self):
        cand = require_candidate()
        data = body()
        job, screening = request.env['hr.job'].sudo().jabjob_by_token(data.get('share_token'))
        if not job or job.jabjob_state != 'published':
            raise ApiError('This job is closed or the link is wrong.', 404, 'not_found')
        # The guided flow asks the questions from any link; a swipe in the app is a one-tap apply without them
        screening = screening or bool(data.get('interview') and job.question_ids)
        vesume = request.env['jabjob.video'].sudo().browse(int(data.get('vesume_id') or 0)).exists()
        if vesume and (vesume.candidate_id != cand or vesume.kind != 'vesume' or vesume.state != 'published'):
            raise ApiError('Pick one of your published Vesumes.')
        vesume = vesume or cand.vesume_for_role(job.jabjob_role_id)
        # Answering the job's questions on video is enough; a Vesume goes along only if they have one
        if not vesume and not screening:
            raise ApiError('Record and publish a Vesume first.', 400, 'vesume_required')
        star = bool(data.get('super'))
        if star and not cand.super_applies_left():
            raise ApiError('You used today\'s Super apply. A new one comes tomorrow.', 400, 'super_used')
        Candidate = request.env['jabjob.candidate'].sudo()
        before = request.env['hr.applicant'].sudo().with_context(active_test=False).search_count(
            [('job_id', '=', job.id), ('jabjob_candidate_id', '=', cand.id)])
        if star or screening:  # screening: the employer hears about it once the answers are sent
            Candidate = Candidate.with_context(jabjob_no_new_applicant_post=True)
        app = Candidate.create_application(cand, job, vesume=vesume)
        if app.jabjob_status == 'withdrawn':
            app.jabjob_reapply(vesume)
            before = 0
        if not app.active:
            raise ApiError('You already applied to this job.')
        if screening:
            # someone who had already applied keeps that Vesume, unless they recorded a new one
            app.jabjob_start_screening(vesume if data.get('vesume_id') or not app.vesume_id else None,
                                       already_applied=bool(before))
            request.env['jabjob.cv.invite'].sudo().by_token(data.get('cv_invite')).filtered(
                lambda i: i.job_id == job and not i.applicant_id).applicant_id = app
        if before:
            return {'application': app.to_api_candidate(), 'super_left': cand.super_applies_left()}
        invite = request.env['jabjob.job.invite'].sudo().search(
            [('job_id', '=', job.id), ('candidate_id', '=', cand.id), ('state', '=', 'open')], limit=1)
        if invite:  # applied from the job page after an invitation: still a match
            invite.write({'state': 'applied', 'applicant_id': app.id, 'answer_date': fields.Datetime.now()})
            app.with_context(jabjob_quiet_shortlist=True).jabjob_shortlist()
        if star:
            app.jabjob_super = True
            if job.employer_id:
                request.env['jabjob.inbox'].sudo().post_employer(
                    job.employer_id, 'super_apply', link=f'/employer/jobs/{job.id}/deck', applicant=app,
                    push=True, values={'name': cand.name, 'job': job.name})
        return {'application': app.to_api_candidate(), 'super_left': cand.super_applies_left()}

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

    @route('/candidate/applications/<int:app_id>/withdraw', methods=['POST'])
    @api
    def withdraw(self, app_id):
        _cand, app = candidate_applicant(app_id)
        try:
            app.jabjob_withdraw()
        except UserError as exc:
            raise ApiError(str(exc)) from exc
        return {'application': app.to_api_candidate()}

    # -- follow companies -------------------------------------------------
    @route('/candidate/following')
    @api
    def following(self):
        cand = require_candidate()
        out = []
        for f in cand.follow_ids:
            org = f.org_id
            org.jabjob_ensure_slug()
            out.append({'id': org.id, 'name': org.name, 'slug': org.jabjob_slug,
                        'logo': f'/api/jabjob/public/photo/{org.id}' if org.image_128 else None,
                        'open_jobs': request.env['hr.job'].sudo().search_count(
                            [('employer_id', '=', org.id), ('jabjob_state', '=', 'published'),
                             ('confidential', '=', False)])})
        return {'companies': out}

    @route('/candidate/follow/<int:org_id>', methods=['POST'])
    @api
    def follow(self, org_id):
        cand = require_candidate()
        org = request.env['res.partner'].sudo().browse(org_id).exists()
        if not org or not org.is_company or org.jabjob_role != 'employer':
            raise NotFound()
        Follow = request.env['jabjob.follow'].sudo()
        existing = Follow.search([('candidate_id', '=', cand.id), ('org_id', '=', org.id)])
        if body().get('follow', True):
            if not existing:
                Follow.create({'candidate_id': cand.id, 'org_id': org.id})
        else:
            existing.unlink()
        return {'following': bool(body().get('follow', True))}

    @route('/candidate/applications/<int:app_id>/submit', methods=['POST'])
    @api
    def submit_replies(self, app_id):
        _cand, app = candidate_applicant(app_id)
        if app.jabjob_questions_expired():
            raise ApiError('The time to answer has passed. The employer can give you more time.')
        if not app.jabjob_can_answer():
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
