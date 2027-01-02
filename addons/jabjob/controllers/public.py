import logging
import secrets

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.http import request

from .common import ApiError, api, body, current_role, route

_logger = logging.getLogger(__name__)


def _can_view_video(video, card=True):
    """``card=False``: leave out the public skill card, whose video is only for people with the card's link."""
    role = current_role()
    user = request.env.user
    if role == 'staff':
        return True
    if video.kind == 'job':
        job = video.job_id
        return job.jabjob_state == 'published' or (
            role == 'employer' and job.employer_id == user.partner_id.commercial_partner_id)
    if video.kind == 'interview':
        # the hiring team, or a manager holding the interview pack link
        itv = request.env['jabjob.interview'].sudo().search([('video_id', '=', video.id)], limit=1)
        rt = request.httprequest.args.get('rt')
        if itv and rt and itv.report_token and secrets.compare_digest(rt, itv.report_token) and \
                itv.report_expires and itv.report_expires > fields.Datetime.now():
            return True
        return role == 'employer' and video.applicant_id.job_id.employer_id == user.partner_id.commercial_partner_id
    if video.candidate_id.user_id == user:
        return True
    if role == 'employer':
        org = user.partner_id.commercial_partner_id
        if video.kind in ('vesume', 'clip') and video.state == 'published':
            return True
        if video.kind == 'reply' and video.applicant_id.job_id.employer_id == org and video.sent_date:
            return True
    # public skill card: the best published Vesume
    cand = video.candidate_id
    return bool(card and cand.skill_card_public and video == cand.best_vesume_id)


def _public_job(job):
    data = job.to_api()
    data['open'] = job.jabjob_state == 'published'
    if not (job.pay_min or job.pay_max) or job.hide_pay:
        data.pop('pay', None)
    if job.confidential:
        data['employer'] = None
    else:
        job.employer_id.jabjob_ensure_slug()
        data['employer_slug'] = job.employer_id.jabjob_slug
        # workplace photos for the job card (swipe deck background, story taps)
        data['covers'] = [p['url'] for p in job.employer_id.jabjob_photo_ids[:4].to_api()]
    count = job.applicant_count_public()
    data['applicants'] = count
    data['label'] = 'first' if count == 0 else 'few' if count < 10 else None
    return data


class JabjobPublicApi(http.Controller):

    @route('/public/photo/<int:partner_id>', auth='public')
    def photo(self, partner_id, **_kw):
        """Profile photo or company logo of a JabJob account (never of other contacts)."""
        partner = request.env['res.partner'].sudo().browse(partner_id).exists()
        if not partner or not partner.image_128 or not (partner.jabjob_role or partner.commercial_partner_id.jabjob_role):
            raise NotFound()
        # Company logos are public. A person's face is only for the person, employers and our staff.
        logo = partner.is_company or (partner.jabjob_role == 'employer' and not partner.parent_id)
        if not logo and partner != request.env.user.partner_id and current_role() not in ('employer', 'staff'):
            raise NotFound()
        stream = request.env['ir.binary']._get_image_stream_from(partner, 'image_256')
        res = stream.get_response(max_age=3600)
        if not logo:
            res.cache_control.public = False
            res.cache_control.private = True
        return res

    @route('/client-error', methods=['POST'], auth='public')
    @api
    def client_error(self):
        """The web app reports its own crashes here, so they land in the server log (and in
        Sentry when SENTRY_DSN is set). Short, text only."""
        data = body()
        msg = str(data.get('message') or '')[:500]
        where = str(data.get('url') or '')[:200].split('?')[0]
        stack = str(data.get('stack') or '')[:2000]
        if msg:
            _logger.error('Web app error at %s: %s\n%s', where, msg, stack)
        return {'ok': True}

    @route('/public/jobs', auth='public')
    @api
    def jobs(self, q='', role_id=None, area_id=None, city=None, availability=None, limit=30, offset=0,
             category_id=None, career_level=None, workplace=None, years=None, posted_within=None, quick=None,
             education_level=None, pay_min=None, sort=None, employer_id=None, **_kw):
        """Open jobs to browse and search. For a signed-in candidate, jobs for their roles and
        area come first and say whether they already applied."""
        domain = [('is_jabjob', '=', True), ('jabjob_state', '=', 'published')]
        q = (q or '').strip()
        if q:
            domain += ['|', '|', '|', '|', '|', ('name', 'ilike', q), ('jabjob_role_id.name', 'ilike', q),
                       '&', ('employer_id.name', 'ilike', q), ('confidential', '=', False),
                       ('area_id.name', 'ilike', q), ('area_id.city', 'ilike', q), ('category_id.name', 'ilike', q)]
        if role_id:
            domain.append(('jabjob_role_id', '=', int(role_id)))
        if area_id:
            domain.append(('area_id', '=', int(area_id)))
        if city:
            domain.append(('area_id.city', '=', city))
        if availability:
            domain.append(('availability', 'in', availability.split(',')))
        if category_id:
            domain.append(('category_id', 'in', [int(c) for c in str(category_id).split(',') if c.isdigit()]))
        if career_level:
            domain.append(('career_level', 'in', career_level.split(',') + [False]))
        if workplace:
            domain.append(('workplace', 'in', workplace.split(',')))
        if education_level:
            domain.append(('education_level', 'in', education_level.split(',') + [False]))
        if years not in (None, ''):
            domain += ['|', ('years_min', '=', 0), ('years_min', '<=', int(years))]
        if pay_min:
            domain.append(('pay_max', '>=', float(pay_min)))
            domain.append(('hide_pay', '=', False))
        if employer_id:
            domain += [('employer_id', '=', int(employer_id)), ('confidential', '=', False)]
        quick = set((quick or '').split(','))
        days = {'today': 1, '3d': 3, 'week': 7, 'month': 30}.get(posted_within or ('today' if 'today' in quick else ''))
        if days:
            from datetime import timedelta
            domain.append(('jabjob_published_date', '>=', fields.Datetime.now() - timedelta(days=days)))
        if 'remote' in quick:
            domain.append(('workplace', 'in', ['remote', 'hybrid']))
        jobs = request.env['hr.job'].sudo().search(domain, order='jabjob_published_date desc, id desc', limit=500)
        if 'few' in quick:
            jobs = jobs.filtered(lambda j: j.applicant_count_public() < 10)
        if 'near' in quick and current_role() == 'candidate':
            me = request.env['jabjob.candidate'].sudo().search([('user_id', '=', request.env.user.id)], limit=1)
            if me.area_id:
                jobs = jobs.filtered(lambda j: j.area_id.city == me.area_id.city or j.workplace == 'remote')
        cand = None
        if current_role() == 'candidate':
            cand = request.env['jabjob.candidate'].sudo().search([('user_id', '=', request.env.user.id)], limit=1)
        applied = set()
        if cand:
            applied = set(request.env['hr.applicant'].sudo().with_context(active_test=False).search(
                [('jabjob_candidate_id', '=', cand.id), ('job_id', 'in', jobs.ids)]).mapped('job_id').ids)

        from ..services import matching
        scores = {j.id: matching.score(cand, j)[0] for j in jobs} if cand else {}
        saved = set(cand.saved_job_ids.job_id.ids) if cand else set()

        # best matches first in steps of 10 points, newest first within a step
        ranked = list(jobs) if sort == 'newest' else sorted(jobs, key=lambda j: -(scores.get(j.id, 0) // 10))
        limit, offset = min(int(limit or 30), 100), int(offset or 0)
        out = []
        for job in ranked[offset:offset + limit]:
            data = _public_job(job)
            data['match'] = scores.get(job.id, 0) >= 60
            data['match_score'] = scores.get(job.id) if cand else None
            data['applied'] = job.id in applied
            data['saved'] = job.id in saved
            data['employer_verified'] = bool(job.employer_id.jabjob_verified)
            data['employer_top'] = bool(job.employer_id.jabjob_top_employer)
            data['employer_photo'] = f'/api/jabjob/public/photo/{job.employer_id.id}' \
                if job.employer_id.image_128 and not job.confidential else None
            out.append(data)
        return {'jobs': out, 'total': len(jobs)}

    @route('/public/jobs/<string:token>', auth='public')
    @api
    def job(self, token):
        job, screening = request.env['hr.job'].sudo().jabjob_by_token(token)
        if not job or job.jabjob_state == 'draft':
            raise NotFound()
        data = _public_job(job)
        # Every link leads to the same guided flow: these questions on camera, in one sitting.
        data['screening'] = screening
        data['question_count'] = len(job.question_ids)
        request.env['jabjob.cv.invite'].sudo().by_token(request.httprequest.args.get('inv')).filtered(
            lambda i: i.job_id == job).mark_opened()
        if current_role() == 'candidate':
            app = request.env['hr.applicant'].sudo().with_context(active_test=False).search(
                [('jabjob_candidate_id.user_id', '=', request.env.user.id), ('job_id', '=', job.id)], limit=1)
            data['applied'] = bool(app) and not app.withdrawn_date
            # still has questions to answer: the link picks up where they stopped
            data['answer_application'] = app.id if app and app.jabjob_can_answer() else None
            # applied without the questions (a swipe in the app, or an older link): ask them now
            data['ask_questions'] = app.jabjob_can_start_screening()
        return {'job': data}

    @route('/public/card/<string:slug>', auth='public')
    @api
    def card(self, slug):
        cand = request.env['jabjob.candidate'].sudo().search(
            [('public_slug', '=', slug), ('skill_card_public', '=', True)], limit=1)
        if not cand or not cand.best_vesume_id:
            raise NotFound()
        v = cand.best_vesume_id
        return {'card': {
            'name': cand.name,
            'roles': cand.role_ids.mapped('name'),
            'skills': cand.skill_ids.mapped('name'),
            'languages': [{'name': l.language_id.name, 'level': l.level} for l in cand.language_line_ids],
            'area': cand.area_id.display_name or None,
            'vesume': {'id': v.id, 'play_url': v.play_url(), 'thumb_url': v.thumb_url(), 'captions_vtt': v.captions_vtt,
                       'duration': v.duration, 'created': fields.Datetime.to_string(v.create_date)},
        }}

    @route('/track', methods=['POST'], auth='public')
    @api
    def track(self):
        """A few app events for analytics. No IP address or device id is kept."""
        from ..models.analytics import EVENTS, PLATFORMS
        data = body()
        name = data.get('name')
        if name not in dict(EVENTS):
            raise ApiError('Unknown event.')
        env = request.env
        job = None
        if data.get('job_token'):
            job = env['hr.job'].sudo().jabjob_by_token(data['job_token'])[0]
        platform = data.get('platform') if data.get('platform') in dict(PLATFORMS) else 'web'
        env['jabjob.event'].sudo().create({
            'name': name,
            'user_id': False if env.user._is_public() else env.user.id,
            'role': current_role() if current_role() in ('candidate', 'employer') else 'visitor',
            'platform': platform,
            'lang': 'ar' if data.get('lang') == 'ar' else 'en',
            'job_id': job.id if job else False,
            'source': str(data.get('source') or '')[:40] or False,
        })
        return {'ok': True}

    @route('/report', methods=['POST'], auth='public')
    @api
    def report(self):
        """Report a video (by id) or a job (by its link token) to JabJob's moderators."""
        data = body()
        env = request.env
        video = job = None
        if data.get('video_id'):
            video = env['jabjob.video'].sudo().browse(int(data['video_id'])).exists()
            if not video or video.state not in ('published', 'uploaded', 'hidden'):
                raise NotFound()
        elif data.get('job_token'):
            job = env['hr.job'].sudo().jabjob_by_token(data['job_token'])[0]
            if not job:
                raise NotFound()
        else:
            raise ApiError('Say which video or job you are reporting.')
        user = None if env.user._is_public() else env.user
        env['jabjob.report'].sudo().file(data.get('reason'), user=user, ip=request.httprequest.remote_addr,
                                         video=video, job=job, note=data.get('note'))
        return {'ok': True}

    # -- local storage backend (development) ---------------------------
    @http.route('/api/jabjob/videos/<int:video_id>/upload', type='http', auth='user',
                methods=['POST', 'PUT'], csrf=False)
    @api
    def upload(self, video_id, **kw):
        video = request.env['jabjob.video'].sudo().browse(video_id).exists()
        if video and video.kind == 'job':
            owner_ok = video.job_id.employer_id == request.env.user.partner_id.commercial_partner_id
        elif video and video.kind == 'interview':
            owner_ok = video.applicant_id.job_id.employer_id == request.env.user.partner_id.commercial_partner_id
        else:
            owner_ok = bool(video) and video.candidate_id.user_id == request.env.user
        if not video or not owner_ok or video.state == 'deleted':
            raise NotFound()
        if video.storage_backend != 'local':
            raise ApiError('Upload this video to object storage.')
        upload = request.httprequest.files.get('file')
        data = upload.read() if upload else request.httprequest.get_data()
        if not data:
            raise ApiError('Empty upload.')
        if len(data) > (600 if video.kind == 'interview' else 150) * 1024 * 1024:
            raise ApiError('Video is too large.')
        ctype = (upload.mimetype if upload else request.httprequest.content_type) or video.mime_type
        video.store_local(data, ctype)
        return {'ok': True, 'size': len(data)}

    @http.route('/api/jabjob/videos/<int:video_id>/thumb', type='http', auth='public', methods=['GET'])
    def thumb(self, video_id, **kw):
        video = request.env['jabjob.video'].sudo().browse(video_id).exists()
        if not video or not video.thumb_attachment_id or video.state == 'deleted' or not _can_view_video(video):
            raise NotFound()
        return request.env['ir.binary']._get_stream_from(video.thumb_attachment_id).get_response(
            as_attachment=False)

    @route('/videos/<int:video_id>/link', auth='public')
    @api
    def video_link(self, video_id):
        """Where to play a video now: links end after an hour, and a new recording gets an MP4 copy."""
        video = request.env['jabjob.video'].sudo().browse(video_id).exists()
        if not video or video.state not in ('uploaded', 'published') or not _can_view_video(video, card=False):
            raise NotFound()
        return {'play_url': video.play_url(), 'processing': video.processing_state or None}

    @http.route('/api/jabjob/videos/<int:video_id>/stream', type='http', auth='public', methods=['GET'])
    def stream(self, video_id, **kw):
        video = request.env['jabjob.video'].sudo().browse(video_id).exists()
        if not video or not video.attachment_id or video.state == 'deleted' or not _can_view_video(video):
            raise NotFound()
        return request.env['ir.binary']._get_stream_from(video.attachment_id).get_response(
            as_attachment=False)
