"""Upload CVs for a job, check the emails found in them, invite the people to the video interview."""
from odoo import http
from odoo.http import request
from werkzeug.exceptions import NotFound

from ..services import cv, email as mailer
from .common import ApiError, api, body, employer_job, route, to_ids

CV_ERRORS = {
    'cv_bad_type': 'This is not a PDF, Word file or photo.',
    'cv_too_big': 'This file is over 10 MB.',
    'cv_locked': 'This PDF is locked with a password.',
    'cv_unreadable': 'This file could not be read.',
}


def _rows(job):
    return request.env['jabjob.cv.invite'].sudo().search([('job_id', '=', job.id)])


def _state(job):
    return {'invites': _rows(job).to_api(), 'email_ready': mailer.configured()}


def _own(job, ids):
    rows = _rows(job).filtered(lambda i: i.id in to_ids(ids))
    if not rows:
        raise NotFound()
    return rows


class JabjobCvInviteApi(http.Controller):

    @route('/employer/jobs/<int:job_id>/cv')
    @api
    def list(self, job_id):
        return _state(employer_job(job_id))

    @route('/employer/jobs/<int:job_id>/cv', methods=['POST'])
    @api
    def upload(self, job_id):
        """One CV per request (the app sends them one after the other)."""
        job = employer_job(job_id)
        if (request.httprequest.content_length or 0) > cv.MAX_BYTES + 100_000:
            raise ApiError(CV_ERRORS['cv_too_big'], 413, 'cv_too_big')
        upload = request.httprequest.files.get('file')
        if not upload:
            raise ApiError('No file.')
        try:
            invite, already = request.env['jabjob.cv.invite'].sudo().add_cv(
                job, request.env.user, upload.read(), upload.filename or '')
        except cv.CvError as exc:
            raise ApiError(CV_ERRORS[exc.code], 400, exc.code) from exc
        return {'invite': invite.to_api()[0], 'already': already}

    @route('/employer/jobs/<int:job_id>/cv/<int:invite_id>', methods=['PUT'])
    @api
    def edit(self, job_id, invite_id):
        data = body()
        invite = _own(employer_job(job_id), [invite_id])
        invite.jabjob_edit(data.get('name'), data.get('email'))
        return {'invite': invite.to_api()[0]}

    @route('/employer/jobs/<int:job_id>/cv/<int:invite_id>/delete', methods=['POST'])
    @api
    def delete(self, job_id, invite_id):
        job = employer_job(job_id)
        _own(job, [invite_id]).unlink()
        return _state(job)

    @route('/employer/jobs/<int:job_id>/cv/send', methods=['POST'])
    @api
    def send(self, job_id):
        data = body()
        job = employer_job(job_id)
        if not data.get('allowed'):
            raise ApiError('Please confirm that you may contact these people.')
        _own(job, data.get('ids')).jabjob_send(request.env.user, data.get('lang'))
        return _state(job)

    # ------------------------------------------------------------------ the invited person
    @route('/public/cv-invite/<string:token>/stop', methods=['POST'], auth='public')
    @api
    def stop(self, token):
        request.env['jabjob.cv.invite'].sudo().by_token(token).stop()
        return {'ok': True}

    @http.route('/api/jabjob/public/cv-invite/<string:token>/unsubscribe', type='http', auth='public',
                methods=['POST'], csrf=False)
    def one_click(self, token, **kw):
        """The mail app's own Unsubscribe button (RFC 8058): a plain POST, no custom header."""
        request.env['jabjob.cv.invite'].sudo().by_token(token).stop()
        return request.make_response('OK')
