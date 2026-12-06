from datetime import timedelta

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.http import request

from .common import (ApiError, api, body, employer_applicant, employer_job, employer_org, reader_lang, route,
                     to_ids)
from ..services import ai


def _job_summary(job):
    data = job.to_api()
    apps = request.env['hr.applicant'].sudo().with_context(active_test=False).search([('job_id', '=', job.id)])
    counts = {}
    for app in apps:
        counts[app.jabjob_status] = counts.get(app.jabjob_status, 0) + 1
    data['counts'] = counts
    data['share_url'] = f'/j/{job.share_token}'
    return data


def _job_detail(job):
    data = job.to_api(detail=True)
    data.update(_job_summary(job))
    data['chat'] = request.env['jabjob.chat.message'].sudo().history(job)
    data['slots'] = [s.to_api() for s in job.slot_ids]
    return data


def _with_contact(app, data):
    """Contact details only once the employer invites to round 2."""
    if app.jabjob_status in ('round2', 'hired'):
        data['contact'] = {'phone': app.partner_id.phone, 'name': app.partner_name}
    return data


class JabjobEmployerApi(http.Controller):

    # -- jobs and conversational creation (E1, E2) ---------------------
    @route('/employer/jobs')
    @api
    def jobs(self):
        org = employer_org()
        jobs = request.env['hr.job'].sudo().with_context(active_test=False).search(
            [('employer_id', '=', org.id), ('is_jabjob', '=', True)], order='create_date desc')
        return {'jobs': [_job_summary(j) for j in jobs]}

    @route('/employer/jobs/chat', methods=['POST'])
    @api
    def job_chat(self):
        """Describe the job in plain words. Creates a draft job on the first
        message, and updates its card on every message."""
        org = employer_org()
        data = body()
        message = (data.get('message') or '').strip()
        if not message:
            raise ApiError('Type a message.')
        Job = request.env['hr.job'].sudo()
        if data.get('job_id'):
            job = employer_job(data['job_id'])
        else:
            job = Job.create({'name': 'New job', 'is_jabjob': True, 'employer_id': org.id,
                              'employer_user_id': request.env.user.id, 'jabjob_state': 'draft'})
        if job.jabjob_state == 'closed':
            raise ApiError('This job is closed.')
        Msg = request.env['jabjob.chat.message'].sudo()
        Msg.create({'job_id': job.id, 'author': 'employer', 'body': message[:4000]})
        result = ai.job_chat(request.env(su=True), job, Msg.history(job))
        ai.apply_job_card(request.env(su=True), job, result.get('job') or {})
        Msg.create({'job_id': job.id, 'author': 'assistant', 'body': result.get('reply') or 'OK.'})
        return {'job': _job_detail(job), 'reply': result.get('reply'), 'ready': bool(result.get('ready'))}

    @route('/employer/jobs/<int:job_id>')
    @api
    def job(self, job_id):
        return {'job': _job_detail(employer_job(job_id))}

    @route('/employer/jobs/<int:job_id>', methods=['PUT', 'POST'])
    @api
    def job_update(self, job_id):
        """Direct edits on the job card (the chat is the main way)."""
        job = employer_job(job_id)
        data = body()
        vals = {}
        for key in ('vesume_prompt', 'shift_notes'):
            if key in data:
                vals[key] = data[key] or False
        if data.get('title'):
            vals['name'] = data['title']
        for key in ('headcount', 'radius_km', 'reply_deadline_hours'):
            if key in data:
                vals[key] = max(1, int(data[key] or 1))
        if job.is_casting:
            casting = data.get('casting') or {}
            if 'gender' in casting:
                vals['casting_gender'] = casting['gender'] or False
            if 'age_min' in casting:
                vals['casting_age_min'] = int(casting['age_min'] or 0)
            if 'age_max' in casting:
                vals['casting_age_max'] = int(casting['age_max'] or 0)
        job.write(vals)
        if 'questions' in data:
            texts = [q.strip() for q in data['questions'] or [] if isinstance(q, str) and q.strip()]
            if not texts:
                raise ApiError('Keep at least one question.')
            job.question_ids.unlink()
            for i, text in enumerate(texts[:5]):
                request.env['jabjob.job.question'].sudo().create({'job_id': job.id, 'sequence': i, 'text': text})
        return {'job': _job_detail(job)}

    @route('/employer/jobs/<int:job_id>/publish', methods=['POST'])
    @api
    def publish(self, job_id):
        job = employer_job(job_id)
        job.action_jabjob_publish()
        return {'job': _job_detail(job)}

    @route('/employer/jobs/<int:job_id>/close', methods=['POST'])
    @api
    def close(self, job_id):
        job = employer_job(job_id)
        job.action_jabjob_close()
        return {'job': _job_detail(job)}

    # -- filter and swipe deck (E3, E4) --------------------------------
    @route('/employer/jobs/<int:job_id>/deck', methods=['POST'])
    @api
    def deck(self, job_id):
        job = employer_job(job_id)
        data = body()
        total, rows = request.env['jabjob.swipe'].sudo().deck(
            job, filters=data.get('filters') or {}, limit=min(int(data.get('limit') or 20), 50))
        lang_ctx = {'lang': reader_lang()} if reader_lang() else {}
        Candidate = request.env['jabjob.candidate'].sudo().with_context(**lang_ctx)
        cards = []
        for cand, _score, _reasons, applied in rows:
            card = Candidate.card_for_employer(cand.with_context(**lang_ctx), job.with_context(**lang_ctx))
            card['applied'] = applied
            cards.append(card)
        # "Seen by the employer" on the candidate's application timeline (first look only)
        if cards:
            request.env['hr.applicant'].sudo().search([
                ('job_id', '=', job.id), ('jabjob_candidate_id', 'in', [c['id'] for c in cards[:3]]),
                ('viewed_date', '=', False)]).write({'viewed_date': fields.Datetime.now()})
        return {'total': total, 'cards': cards}

    @route('/employer/jobs/<int:job_id>/swipe', methods=['POST'])
    @api
    def swipe(self, job_id):
        job = employer_job(job_id)
        data = body()
        cand = request.env['jabjob.candidate'].sudo().browse(int(data.get('candidate_id') or 0)).exists()
        if not cand:
            raise NotFound()
        swipe, app = request.env['jabjob.swipe'].sudo().do_swipe(
            job, cand, data.get('direction'), request.env.user)
        return {'swipe_id': swipe.id, 'applicant_id': app.id if app else None, 'direction': swipe.direction}

    @route('/employer/jobs/<int:job_id>/undo', methods=['POST'])
    @api
    def undo(self, job_id):
        job = employer_job(job_id)
        swipe = request.env['jabjob.swipe'].sudo().undo_last(job, request.env.user)
        lang_ctx = {'lang': reader_lang()} if reader_lang() else {}
        return {'candidate': request.env['jabjob.candidate'].sudo().with_context(**lang_ctx).card_for_employer(
            swipe.candidate_id.with_context(**lang_ctx), job.with_context(**lang_ctx))}

    # -- shortlist, questions, compare (E5, E6) -------------------------
    @route('/employer/jobs/<int:job_id>/applicants')
    @api
    def applicants(self, job_id, status=None, **kw):
        job = employer_job(job_id)
        apps = request.env['hr.applicant'].sudo().with_context(active_test=False).search(
            [('job_id', '=', job.id)], order='employer_rating desc, match_score desc, id')
        statuses = set((status or '').split(',')) - {''}
        if statuses:
            apps = apps.filtered(lambda a: a.jabjob_status in statuses)
        return {'applicants': [_with_contact(a, a.to_api_employer()) for a in apps]}

    @route('/employer/jobs/<int:job_id>/questions/send', methods=['POST'])
    @api
    def send_questions(self, job_id):
        job = employer_job(job_id)
        data = body()
        apps = self._job_apps(job, data.get('applicant_ids'))
        if data.get('questions'):
            texts = [q.strip() for q in data['questions'] if isinstance(q, str) and q.strip()]
            if texts:
                job.question_ids.unlink()
                for i, text in enumerate(texts[:5]):
                    request.env['jabjob.job.question'].sudo().create({'job_id': job.id, 'sequence': i, 'text': text})
        apps.jabjob_send_questions(hours=data.get('hours'))
        return {'applicants': [a.to_api_employer() for a in apps]}

    @route('/employer/applicants/<int:app_id>/rate', methods=['POST'])
    @api
    def rate(self, app_id):
        app = employer_applicant(app_id)
        data = body()
        app.jabjob_rate(rating=data.get('rating'), notes=data.get('notes'))
        return {'applicant': _with_contact(app, app.to_api_employer())}

    # -- round 2 and decision (E7, E8) ---------------------------------
    @route('/employer/jobs/<int:job_id>/slots', methods=['POST'])
    @api
    def add_slots(self, job_id):
        job = employer_job(job_id)
        Slot = request.env['jabjob.slot'].sudo()
        for item in body().get('slots') or []:
            start = fields.Datetime.to_datetime(item.get('start'))
            if not start or start < fields.Datetime.now():
                raise ApiError('Each slot needs a start time in the future.')
            Slot.create({'job_id': job.id, 'start': start,
                         'duration_minutes': int(item.get('duration_minutes') or 30),
                         'mode': item.get('mode') if item.get('mode') in ('in_person', 'video') else 'in_person',
                         'location': item.get('location') or False})
        return {'slots': [s.to_api() for s in job.slot_ids]}

    @route('/employer/jobs/<int:job_id>/slots/<int:slot_id>/delete', methods=['POST'])
    @api
    def delete_slot(self, job_id, slot_id):
        job = employer_job(job_id)
        slot = job.slot_ids.filtered(lambda s: s.id == slot_id)
        if not slot:
            raise NotFound()
        if slot.applicant_id:
            raise ApiError('A candidate booked this slot.')
        slot.unlink()
        return {'slots': [s.to_api() for s in job.slot_ids]}

    @route('/employer/jobs/<int:job_id>/round2', methods=['POST'])
    @api
    def round2(self, job_id):
        job = employer_job(job_id)
        if not job.slot_ids.filtered(lambda s: not s.applicant_id and s.start > fields.Datetime.now()):
            raise ApiError('Add interview slots first, so candidates can pick a time.')
        apps = self._job_apps(job, body().get('applicant_ids'))
        apps.jabjob_invite_round2()
        return {'applicants': [_with_contact(a, a.to_api_employer()) for a in apps]}

    @route('/employer/applicants/<int:app_id>/decide', methods=['POST'])
    @api
    def decide(self, app_id):
        app = employer_applicant(app_id)
        if not app.active:
            raise ApiError('This candidate is no longer in the running.')
        app.jabjob_decide(bool(body().get('hired')))
        return {'applicant': _with_contact(app, app.to_api_employer())}

    @route('/employer/bulk/reject', methods=['POST'])
    @api
    def bulk_reject(self):
        """Mass hiring helper: reject many applicants at once."""
        ids = to_ids(body().get('applicant_ids'))
        apps = request.env['hr.applicant'].sudo()
        for app_id in ids:
            apps |= employer_applicant(app_id)
        apps.filtered('active').jabjob_reject()
        return {'rejected': apps.ids}

    def _job_apps(self, job, ids):
        ids = to_ids(ids)
        if not ids:
            raise ApiError('Pick at least one candidate.')
        apps = request.env['hr.applicant'].sudo().with_context(active_test=False).browse(ids).exists()
        if len(apps) != len(set(ids)) or apps.job_id != job:
            raise NotFound()
        return apps
