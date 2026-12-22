import base64

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.http import request

from .common import ApiError, api, body, current_role, require_candidate, route
from ..services import matching


def _job_card(job, cand=None, saved=False, applied=False):
    from .public import _public_job
    data = _public_job(job)
    if cand:
        data['match_score'] = matching.score(cand, job)[0]
    data['saved'] = saved
    data['applied'] = applied
    hidden = job.confidential
    data['employer_verified'] = bool(job.employer_id.jabjob_verified)
    data['employer_top'] = bool(job.employer_id.jabjob_top_employer) and not hidden
    data['employer_photo'] = f'/api/jabjob/public/photo/{job.employer_id.id}' \
        if job.employer_id.image_128 and not hidden else None
    return data


class JabjobCandidateExtraApi(http.Controller):

    # -- home -------------------------------------------------------------------
    @route('/candidate/home')
    @api
    def home(self):
        """Everything the candidate's home screen shows, in one call."""
        cand = require_candidate()
        now = fields.Datetime.now()
        apps = cand.applicant_ids.with_context(active_test=False)
        # Next things to do, most urgent first
        todo = []
        for app in apps.filtered(lambda a: a.jabjob_status == 'offer'):
            todo.append({'kind': 'offer', 'applicant_id': app.id, 'job': app.job_id.name,
                         'employer': app.jabjob_employer_name()})
        for app in apps.filtered(lambda a: a.jabjob_can_answer()):
            todo.append({'kind': 'answer', 'applicant_id': app.id, 'job': app.job_id.name,
                         'employer': app.jabjob_employer_name(),
                         'deadline': fields.Datetime.to_string(app.questions_deadline) if app.questions_deadline else None})
        Slot = request.env['jabjob.slot'].sudo()
        for app in apps.filtered(lambda a: a.jabjob_status == 'round2'):
            slot = Slot.search([('applicant_id', '=', app.id)], limit=1)
            if slot and slot.start > now:
                todo.append({'kind': 'interview', 'applicant_id': app.id, 'job': app.job_id.name,
                             'employer': app.jabjob_employer_name(), 'slot': slot.to_api()})
            elif not slot and app.job_id.jabjob_free_slots():
                todo.append({'kind': 'book', 'applicant_id': app.id, 'job': app.job_id.name,
                             'employer': app.jabjob_employer_name()})
        # Jobs for you: best matches among open jobs not applied to yet
        applied = apps.job_id
        Job = request.env['hr.job'].sudo()
        domain = [('is_jabjob', '=', True), ('jabjob_state', '=', 'published'), ('id', 'not in', applied.ids)]
        if cand.role_ids:
            pool = Job.search(domain + [('jabjob_role_id', 'in', cand.role_ids.ids)], limit=150,
                              order='jabjob_published_date desc')
            pool |= Job.search(domain, limit=50, order='jabjob_published_date desc')
        else:
            pool = Job.search(domain, limit=100, order='jabjob_published_date desc')
        saved = set(cand.saved_job_ids.job_id.ids)
        ranked = sorted(pool, key=lambda j: -matching.score(cand, j)[0])[:8]
        counts = {}
        for app in apps:
            counts[app.jabjob_status] = counts.get(app.jabjob_status, 0) + 1
        return {
            'name': cand.name,
            'photo_url': f'/api/jabjob/public/photo/{cand.partner_id.id}' if cand.partner_id.image_128 else None,
            'completeness': cand.completeness(),
            'todo': todo,
            'jobs': [_job_card(j, cand, saved=j.id in saved) for j in ranked],
            'counts': counts,
            'vesumes': len(cand.video_ids.filtered(lambda v: v.kind == 'vesume' and v.state == 'published')),
            'saved': len(saved),
            'alerts': len(cand.alert_ids),
            'skill_card_slug': cand.public_slug,
            'viewers': len(request.env['jabjob.vesume.view'].for_candidate(cand, days=30)),
            'invites': request.env['jabjob.job.invite'].sudo().search_count(
                [('candidate_id', '=', cand.id), ('state', '=', 'open'), ('job_id.jabjob_state', '=', 'published')]),
        }

    # -- main Vesume --------------------------------------------------------------
    @route('/candidate/videos/<int:video_id>/main', methods=['POST'])
    @api
    def set_main(self, video_id):
        cand = require_candidate()
        video = request.env['jabjob.video'].sudo().browse(video_id).exists()
        if not video or video.candidate_id != cand or video.kind != 'vesume' or video.state != 'published':
            raise ApiError('Pick one of your published Vesumes.')
        cand.main_vesume_id = video
        return {'ok': True, 'main_vesume_id': video.id}

    # -- portfolio ----------------------------------------------------------------
    @route('/candidate/portfolio', methods=['POST'])
    @api
    def portfolio_add(self):
        cand = require_candidate()
        data = body()
        kind = data.get('kind') if data.get('kind') in ('photo', 'certificate', 'link') else 'photo'
        title = (data.get('title') or '').strip()[:120]
        if not title:
            raise ApiError('Give it a short title.')
        vals = {'candidate_id': cand.id, 'kind': kind, 'title': title}
        if kind == 'link':
            url = (data.get('url') or '').strip()
            if not url.startswith(('https://', 'http://')):
                raise ApiError('Links start with https://')
            vals['url'] = url[:500]
        else:
            img = data.get('image') or ''
            if not img.startswith('data:image/') or ',' not in img:
                raise ApiError('Add a photo.')
            raw = img.split(',', 1)[1]
            if len(raw) > 6 * 1024 * 1024:
                raise ApiError('The photo is too large.')
            vals['image'] = raw
        request.env['jabjob.portfolio.item'].sudo().create(vals)
        return {'portfolio': cand.portfolio_ids.to_api()}

    @route('/candidate/portfolio/<int:item_id>/delete', methods=['POST'])
    @api
    def portfolio_delete(self, item_id):
        cand = require_candidate()
        cand.portfolio_ids.filtered(lambda i: i.id == item_id).unlink()
        return {'portfolio': cand.portfolio_ids.to_api()}

    @route('/public/portfolio/<int:item_id>/image', auth='public')
    def portfolio_image(self, item_id, **_kw):
        item = request.env['jabjob.portfolio.item'].sudo().browse(item_id).exists()
        if not item or not item.image:
            raise NotFound()
        cand = item.candidate_id
        role = current_role()
        if not (cand.skill_card_public or role in ('employer', 'staff') or cand.user_id == request.env.user):
            raise NotFound()
        return request.env['ir.binary']._get_image_stream_from(item, 'image').get_response(max_age=3600)

    # -- saved jobs ---------------------------------------------------------------
    @route('/candidate/saved')
    @api
    def saved(self):
        cand = require_candidate()
        applied = set(cand.applicant_ids.with_context(active_test=False).filtered(
            lambda a: not a.withdrawn_date).job_id.ids)
        jobs = cand.saved_job_ids.job_id
        return {'jobs': [_job_card(j, cand, saved=True, applied=j.id in applied) for j in jobs
                         if j.jabjob_state == 'published' or j.id in applied]}

    @route('/candidate/saved', methods=['POST'])
    @api
    def save(self):
        cand = require_candidate()
        data = body()
        job = request.env['hr.job'].sudo().search([('share_token', '=', data.get('job_token') or '-')], limit=1)
        if not job:
            raise NotFound()
        Saved = request.env['jabjob.saved.job'].sudo()
        existing = Saved.search([('candidate_id', '=', cand.id), ('job_id', '=', job.id)])
        if data.get('saved', True) and not existing:
            Saved.create({'candidate_id': cand.id, 'job_id': job.id})
        elif not data.get('saved', True):
            existing.unlink()
        return {'saved': bool(data.get('saved', True))}

    # -- job alerts ---------------------------------------------------------------
    @route('/candidate/alerts')
    @api
    def alerts(self):
        return {'alerts': require_candidate().alert_ids.to_api()}

    @route('/candidate/alerts', methods=['POST'])
    @api
    def alert_add(self):
        cand = require_candidate()
        if len(cand.alert_ids) >= 10:
            raise ApiError('Up to 10 alerts. Delete one first.')
        data = body()
        role = request.env['jabjob.role'].sudo().browse(int(data.get('role_id') or 0)).exists()
        name = (data.get('name') or '').strip() or ' · '.join(
            x for x in [data.get('q'), role.name, data.get('city')] if x) or 'All jobs'
        request.env['jabjob.job.alert'].sudo().create({
            'candidate_id': cand.id, 'name': name[:80], 'q': (data.get('q') or '').strip()[:80] or False,
            'role_id': role.id or False, 'city': data.get('city') or False,
            'availability': data.get('availability') or False})
        return {'alerts': cand.alert_ids.to_api()}

    @route('/candidate/alerts/<int:alert_id>/delete', methods=['POST'])
    @api
    def alert_delete(self, alert_id):
        cand = require_candidate()
        cand.alert_ids.filtered(lambda a: a.id == alert_id).unlink()
        return {'alerts': cand.alert_ids.to_api()}
