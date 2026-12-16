"""Recommended candidates and invites, referrals, candidate reviews of employers."""
from werkzeug.exceptions import NotFound

from odoo import http
from odoo.exceptions import UserError
from odoo.http import request

from .common import ApiError, api, body, candidate_applicant, employer_job, reader_lang, require_candidate, route
from .employer_extra import _app_base


class JabjobGrowthApi(http.Controller):

    # -- smart matching: recommended candidates, invite to apply -------------------
    @route('/employer/jobs/<int:job_id>/recommended')
    @api
    def recommended(self, job_id):
        job = employer_job(job_id)
        _total, rows = request.env['jabjob.swipe'].sudo().deck(job, filters={}, limit=40)
        invited = request.env['jabjob.job.invite'].sudo().search([('job_id', '=', job.id)]).candidate_id
        lang_ctx = {'lang': reader_lang()} if reader_lang() else {}
        Candidate = request.env['jabjob.candidate'].sudo().with_context(**lang_ctx)
        out = []
        for cand, score, _reasons, applied in rows:
            if applied or score < 40:
                continue
            card = Candidate.card_for_employer(cand.with_context(**lang_ctx), job.with_context(**lang_ctx))
            card['invited'] = cand in invited
            out.append(card)
            if len(out) >= 10:
                break
        return {'candidates': out}

    @route('/employer/jobs/<int:job_id>/invite', methods=['POST'])
    @api
    def invite(self, job_id):
        job = employer_job(job_id)
        cand = request.env['jabjob.candidate'].sudo().browse(int(body().get('candidate_id') or 0)).exists()
        if not cand:
            raise NotFound()
        try:
            request.env['jabjob.job.invite'].sudo().invite(job, cand, request.env.user, _app_base())
        except UserError as exc:
            raise ApiError(str(exc)) from exc
        return {'ok': True}

    # -- referrals --------------------------------------------------------------------
    @route('/referral')
    @api
    def referral(self):
        partner = request.env.user.partner_id.sudo()
        code = partner.jabjob_get_ref_code()
        joined = request.env['res.partner'].sudo().search_count([('jabjob_referred_by_id', '=', partner.id)])
        from ..models.viral import reward_amounts
        amounts = reward_amounts()
        return {'code': code, 'url': f'{_app_base()}/?ref={code}', 'joined': joined,
                'earned': request.env['jabjob.referral.reward'].sudo().summary_for(partner),
                'rewards': {k: amounts[k] for k in ('cand_vesume_days', 'cand_employer_days', 'cand_payment_days',
                                                    'emp_unlocks', 'welcome_unlocks', 'emp_free_months')},
                'bonus_unlocks': partner.commercial_partner_id.jabjob_bonus_unlocks
                if partner.jabjob_role == 'employer' else 0}

    # -- candidate rates the employer ---------------------------------------------------
    @route('/candidate/applications/<int:app_id>/review', methods=['POST'])
    @api
    def review(self, app_id):
        _cand, app = candidate_applicant(app_id)
        data = body()
        try:
            request.env['jabjob.employer.review'].sudo().submit(app, data.get('stars'), data.get('comment'))
        except UserError as exc:
            raise ApiError(str(exc)) from exc
        return {'application': app.to_api_candidate()}
