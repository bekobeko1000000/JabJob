from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request

from .common import ApiError, api, current_role, route


def _can_view_video(video):
    role = current_role()
    user = request.env.user
    if role == 'staff':
        return True
    if video.candidate_id.user_id == user:
        return True
    if role == 'employer':
        org = user.partner_id.commercial_partner_id
        if video.kind == 'vesume' and video.state == 'published':
            return True
        if video.kind == 'reply' and video.applicant_id.job_id.employer_id == org and video.sent_date:
            return True
    # public skill card: the best published Vesume
    cand = video.candidate_id
    return bool(cand.skill_card_public and video == cand.best_vesume_id)


class JabjobPublicApi(http.Controller):

    @route('/public/jobs/<string:token>', auth='public')
    @api
    def job(self, token):
        job = request.env['hr.job'].sudo().search([('share_token', '=', token)], limit=1)
        if not job or job.jabjob_state == 'draft':
            raise NotFound()
        data = job.to_api()
        data['open'] = job.jabjob_state == 'published'
        data.pop('pay', None) if not (job.pay_min or job.pay_max) else None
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
            'vesume': {'id': v.id, 'play_url': v.play_url(), 'captions_vtt': v.captions_vtt,
                       'duration': v.duration},
        }}

    # -- local storage backend (development) ---------------------------
    @http.route('/api/jabjob/videos/<int:video_id>/upload', type='http', auth='user',
                methods=['POST', 'PUT'], csrf=False)
    @api
    def upload(self, video_id, **kw):
        video = request.env['jabjob.video'].sudo().browse(video_id).exists()
        if not video or video.candidate_id.user_id != request.env.user or video.state == 'deleted':
            raise NotFound()
        if video.storage_backend != 'local':
            raise ApiError('Upload this video to object storage.')
        upload = request.httprequest.files.get('file')
        data = upload.read() if upload else request.httprequest.get_data()
        if not data:
            raise ApiError('Empty upload.')
        if len(data) > 150 * 1024 * 1024:
            raise ApiError('Video is too large.')
        ctype = (upload.mimetype if upload else request.httprequest.content_type) or video.mime_type
        video.store_local(data, ctype)
        return {'ok': True, 'size': len(data)}

    @http.route('/api/jabjob/videos/<int:video_id>/stream', type='http', auth='public', methods=['GET'])
    def stream(self, video_id, **kw):
        video = request.env['jabjob.video'].sudo().browse(video_id).exists()
        if not video or not video.attachment_id or video.state == 'deleted' or not _can_view_video(video):
            raise NotFound()
        return request.env['ir.binary']._get_stream_from(video.attachment_id).get_response(
            as_attachment=False)
