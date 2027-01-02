"""Talent search: employers swipe through the candidate pool's Vesumes with a few filters."""
from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.exceptions import UserError
from odoo.http import request

from .common import ApiError, api, body, employer_job, employer_org, reader_lang, route
from ..models.billing import PlanLimit


def _cards(cands, org, job=None):
    lang_ctx = {'lang': reader_lang()} if reader_lang() else {}
    Candidate = request.env['jabjob.candidate'].sudo().with_context(**lang_ctx)
    j = job.with_context(**lang_ctx) if job else None
    # Someone who applied to one of this company's jobs: show for which job, and every answer they sent
    apps = request.env['hr.applicant'].sudo().with_context(**lang_ctx).search(
        [('job_id.employer_id', '=', org.id), ('jabjob_candidate_id', 'in', cands.ids)], order='create_date desc')
    out = []
    for c in cands:
        card = Candidate.card_for_employer(c.with_context(**lang_ctx), j)
        mine = apps.filtered(lambda a, c=c: a.jabjob_candidate_id == c and not a.jabjob_screening_open())
        app = (mine.filtered('answers_date') or mine)[:1]
        card['applied_job'] = {'id': app.job_id.id, 'title': app.job_id.name} if app else None
        card['answers'] = app.jabjob_answers_api() if app else []
        out.append(card)
    return out


class JabjobTalentApi(http.Controller):

    @route('/employer/talent')
    @api
    def search(self, role_id=None, area_id=None, lang=None, availability=None, job_id=None, **kw):
        org = employer_org()
        job = employer_job(job_id) if job_id else None
        filters = dict(kw, lang_code=lang)
        total, cands = request.env['jabjob.talent.mark'].sudo().search_pool(
            org, role_id=role_id, area_id=area_id, lang_code=lang, availability=availability, limit=20,
            filters=filters)
        return {'total': total, 'cards': _cards(cands, org, job)}

    @route('/employer/talent/swipe', methods=['POST'])
    @api
    def swipe(self):
        """Left = skip. Right = save; with a job, shortlist for it and (optionally) send the
        job's video questions at once, so the candidate answers on camera right away."""
        org = employer_org()
        data = body()
        cand = request.env['jabjob.candidate'].sudo().browse(int(data.get('candidate_id') or 0)).exists()
        if not cand:
            raise NotFound()
        Mark = request.env['jabjob.talent.mark'].sudo()
        if Mark.search_count([('org_id', '=', org.id), ('candidate_id', '=', cand.id)]):
            raise ApiError('You already swiped this candidate.')
        vals = {'org_id': org.id, 'candidate_id': cand.id, 'user_id': request.env.user.id,
                'kind': 'saved' if data.get('direction') == 'right' else 'skipped'}
        out = {'kind': vals['kind'], 'applicant_id': None, 'questions_sent': False}
        if vals['kind'] == 'saved' and data.get('job_id'):
            job = employer_job(data['job_id'])
            try:
                _swipe, app = request.env['jabjob.swipe'].sudo().do_swipe(job, cand, 'right', request.env.user)
                if data.get('send_questions') and job.question_ids and app.jabjob_status == 'shortlisted':
                    app.jabjob_send_questions(hours=data.get('hours'))
                    out['questions_sent'] = True
            except PlanLimit:
                raise  # the app opens the plans screen for this one
            except UserError as exc:
                raise ApiError(str(exc)) from exc
            vals.update(job_id=job.id, applicant_id=app.id)
            out['applicant_id'] = app.id
        Mark.create(vals)
        request.env['jabjob.vesume.view'].log(org, cand, job=request.env['hr.job'].sudo().browse(
            vals.get('job_id') or []), source='talent')
        return out

    @route('/employer/talent/undo', methods=['POST'])
    @api
    def undo(self):
        org = employer_org()
        mark = request.env['jabjob.talent.mark'].sudo().search(
            [('org_id', '=', org.id), ('user_id', '=', request.env.user.id), ('applicant_id', '=', False)], limit=1)
        if not mark:
            raise ApiError('Nothing to undo.')
        cand = mark.candidate_id
        mark.unlink()
        return {'candidate': _cards(cand, org)[0]}

    @route('/employer/talent/saved')
    @api
    def saved(self):
        org = employer_org()
        marks = request.env['jabjob.talent.mark'].sudo().search([('org_id', '=', org.id), ('kind', '=', 'saved')])
        out = []
        for m, card in zip(marks, _cards(marks.candidate_id, org)):
            card.update(job=m.job_id.name or None, job_id=m.job_id.id or None, applicant_id=m.applicant_id.id or None,
                        saved_date=fields.Datetime.to_string(m.create_date))
            out.append(card)
        return {'cards': out}

    @route('/employer/talent/saved/<int:cand_id>/remove', methods=['POST'])
    @api
    def saved_remove(self, cand_id):
        org = employer_org()
        request.env['jabjob.talent.mark'].sudo().search(
            [('org_id', '=', org.id), ('candidate_id', '=', cand_id)]).unlink()
        return self.saved()

    @route('/public/top-employers', auth='public')
    @api
    def top_employers(self):
        orgs = request.env['res.partner'].sudo().search(
            [('jabjob_top_employer', '=', True), ('is_company', '=', True)], limit=12)
        Job = request.env['hr.job'].sudo()
        out = []
        for org in orgs:
            n = Job.search_count([('employer_id', '=', org.id), ('is_jabjob', '=', True),
                                  ('jabjob_state', '=', 'published')])
            org.jabjob_ensure_slug()
            out.append({'id': org.id, 'name': org.name, 'slug': org.jabjob_slug, 'open_jobs': n,
                        'verified': bool(org.jabjob_verified),
                        'logo': f'/api/jabjob/public/photo/{org.id}' if org.image_128 else None})
        out.sort(key=lambda o: -o['open_jobs'])
        return {'employers': out}
