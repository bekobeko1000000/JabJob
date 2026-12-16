"""Viral loop: shareable Vesume video (TikTok, Reels, WhatsApp Status) and the hired card."""
from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request

from .common import ApiError, api, body, candidate_applicant, require_candidate, route
from .employer_extra import _app_base


def share_target(cand):
    """Where the end card's QR code leads: the skill card (or the app) with the candidate's referral
    code, so friends who join from a shared video count as their referrals."""
    code = cand.partner_id.sudo().jabjob_get_ref_code()
    base = _app_base()
    if cand.skill_card_public:
        return f'{base}/card/{cand.public_slug}?ref={code}'
    return f'{base}/?ref={code}'


def _my_vesume(video_id):
    cand = require_candidate()
    video = request.env['jabjob.video'].sudo().browse(video_id).exists()
    if not video or video.candidate_id != cand or video.kind != 'vesume':
        raise NotFound()
    return cand, video


def _share_api(cand, video):
    return {'state': video.share_state or None, 'url': video.share_download_url(),
            'link': video.share_url_target or share_target(cand)}


class JabjobViralApi(http.Controller):

    @route('/candidate/videos/<int:video_id>/share-video')
    @api
    def share_status(self, video_id):
        cand, video = _my_vesume(video_id)
        return {'share': _share_api(cand, video)}

    @route('/candidate/videos/<int:video_id>/share-video', methods=['POST'])
    @api
    def share_request(self, video_id):
        cand, video = _my_vesume(video_id)
        if video.state != 'published':
            raise ApiError('Publish this Vesume first: only published Vesumes can be shared.')
        lang = body().get('lang') or cand.partner_id.jabjob_lang or 'en'
        video.request_share_video(share_target(cand), lang)
        return {'share': _share_api(cand, video)}

    @http.route('/api/jabjob/videos/<int:video_id>/share.mp4', type='http', auth='user', methods=['GET'])
    def share_file(self, video_id, **kw):
        """The shareable MP4 when videos are kept in Odoo (development). Only for its owner."""
        video = request.env['jabjob.video'].sudo().browse(video_id).exists()
        if not video or not video.share_attachment_id or video.state != 'published' or \
                video.candidate_id.user_id != request.env.user:
            raise NotFound()
        return request.env['ir.binary']._get_stream_from(video.share_attachment_id).get_response(
            as_attachment=False)

    @route('/candidate/applications/<int:app_id>/hired-card')
    @api
    def hired_card(self, app_id):
        """What goes on the "I got hired via JabJob" card. The company is left out when the job was
        posted as confidential; the link carries the candidate's referral code."""
        cand, app = candidate_applicant(app_id)
        if app.jabjob_status != 'hired':
            raise ApiError('This card is for jobs you got.')
        job = app.job_id
        code = cand.partner_id.sudo().jabjob_get_ref_code()
        return {'card': {
            'first_name': (cand.name or '').split(' ')[0],
            'job': job.name,
            'employer': None if job.confidential else job.employer_id.name,
            'link': f'{_app_base()}/?ref={code}',
            'days': (app.hired_date.date() - app.create_date.date()).days if app.hired_date else None,
        }}
