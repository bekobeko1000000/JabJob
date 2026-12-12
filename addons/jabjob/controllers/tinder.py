"""Swipe-app endpoints (Tinder layout gaps): "Interested in you", invitations, matches,
super apply allowance and undoing an in-place apply."""
from datetime import timedelta

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.exceptions import UserError
from odoo.http import request

from .common import ApiError, api, body, candidate_applicant, require_candidate, route

UNDO_APPLY_MINUTES = 10


def _match_api(app):
    job, org = app.job_id, app.job_id.employer_id
    hidden = job.confidential
    return {
        'applicant_id': app.id, 'status': app.jabjob_status,
        'job': {'id': job.id, 'title': job.name, 'token': job.share_token},
        'employer': None if hidden else org.name,
        'employer_photo': None if hidden or not org.image_128 else f'/api/jabjob/public/photo/{org.id}',
        'date': fields.Datetime.to_string(app.swipe_date or app.write_date),
        'super': bool(app.jabjob_super),
    }


class JabjobTinderApi(http.Controller):

    @route('/candidate/interested')
    @api
    def interested(self):
        """Everyone who showed interest: invitations, matches (shortlisted after applying) and views."""
        cand = require_candidate()
        invites = request.env['jabjob.job.invite'].sudo().search(
            [('candidate_id', '=', cand.id), ('create_date', '>=', fields.Datetime.now() - timedelta(days=60))])
        apps = request.env['hr.applicant'].sudo().search(
            [('jabjob_candidate_id', '=', cand.id), ('swipe', '=', 'right')], order='swipe_date desc')
        matches = apps.filtered(lambda a: a.jabjob_is_match())
        return {
            'invites': invites.to_api(),
            'matches': [_match_api(a) for a in matches],
            'viewers': request.env['jabjob.vesume.view'].for_candidate(cand),
            'super_left': cand.super_applies_left(),
        }

    @route('/candidate/invites/<int:invite_id>/answer', methods=['POST'])
    @api
    def invite_answer(self, invite_id):
        cand = require_candidate()
        inv = request.env['jabjob.job.invite'].sudo().browse(invite_id).exists()
        if not inv or inv.candidate_id != cand:
            raise NotFound()
        try:
            app = inv.answer(bool(body().get('accept')))
        except UserError as exc:
            code = 'vesume_required' if 'Vesume' in str(exc) else 'error'
            raise ApiError(str(exc), 400, code) from exc
        return {'invite': inv.to_api()[0], 'match': _match_api(app) if app else None}

    @route('/candidate/matches')
    @api
    def matches(self):
        """Matches the candidate has not seen yet, for the "It's a match" screen."""
        cand = require_candidate()
        return {'matches': [_match_api(a) for a in cand.unseen_matches()]}

    @route('/candidate/matches/seen', methods=['POST'])
    @api
    def matches_seen(self):
        cand = require_candidate()
        ids = [int(i) for i in body().get('ids') or [] if str(i).isdigit()]
        request.env['hr.applicant'].sudo().search(
            [('id', 'in', ids), ('jabjob_candidate_id', '=', cand.id)]).write({'jabjob_match_seen': True})
        return {'ok': True}

    @route('/candidate/super')
    @api
    def super_left(self):
        return {'left': require_candidate().super_applies_left()}

    @route('/candidate/applications/<int:app_id>/undo', methods=['POST'])
    @api
    def undo_apply(self, app_id):
        """Undo a swipe-right apply within a few minutes, before the employer acted on it."""
        _cand, app = candidate_applicant(app_id)
        fresh = app.create_date and app.create_date >= fields.Datetime.now() - timedelta(minutes=UNDO_APPLY_MINUTES)
        if not fresh or app.swipe or app.jabjob_status != 'sent' or app.reply_video_ids:
            raise ApiError('This application can no longer be undone. You can withdraw it instead.')
        request.env['jabjob.job.invite'].sudo().search([('applicant_id', '=', app.id)]).write(
            {'state': 'open', 'applicant_id': False, 'answer_date': False})
        app.sudo().unlink()
        return {'ok': True}
