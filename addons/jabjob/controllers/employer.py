from datetime import timedelta

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.http import request

from .candidate import _limit, dictation
from .common import (ApiError, api, body, employer_applicant, employer_job, employer_org, reader_lang, route,
                     to_ids)
from ..models.catalog import AVAILABILITY, CAREER_LEVEL, EDUCATION_LEVEL, EXPERIENCE, PAY_PERIOD, WORKPLACE
from ..models.video import video_type
from ..services import ai


def _job_summary(job):
    data = job.to_api()
    apps = request.env['hr.applicant'].sudo().with_context(active_test=False).search([('job_id', '=', job.id)])
    counts = {}
    for app in apps:
        counts[app.jabjob_status] = counts.get(app.jabjob_status, 0) + 1
    data['counts'] = counts
    data['share_url'] = f'/j/{job.share_token}'
    data['screen_token'] = job.jabjob_ensure_screen_token()
    hired = len(apps.filtered(lambda a: a.jabjob_status == 'hired'))
    data['hired'] = hired
    data['filled'] = bool(hired and hired >= (job.headcount or 1))
    data['waiting'] = len(job.jabjob_still_waiting())
    data['company_check'] = job.employer_id.jabjob_verify_state or 'missing' if job.jabjob_state == 'pending' else None
    data['screening_open'] = len(apps.filtered(lambda a: a.jabjob_screening_open()))
    return data


def _job_detail(job):
    data = job.to_api(detail=True)
    data.update(_job_summary(job))
    data['chat'] = request.env['jabjob.chat.message'].sudo().history(job)
    data['slots'] = [s.to_api() for s in job.slot_ids]
    return data


def _with_contact(app, data):
    """Contact details only once the employer invites to round 2."""
    if app.jabjob_status in ('round2', 'offer', 'hired'):
        data['contact'] = {'phone': app.partner_id.phone, 'name': app.partner_name}
    return data


def filter_applicants(apps, args):
    """Filters inside one job's applicants (same keys as talent search, plus answered, min_match,
    min_score, label_id, sort)."""
    from ..models.talent import talent_filter_domain
    args = dict(args or {})
    domain = talent_filter_domain(args)
    if args.get('area_id'):
        domain.append(('area_id', '=', int(args['area_id'])))
    if args.get('availability'):
        domain.append(('availability', '=', args['availability']))
    if domain:
        ok = request.env['jabjob.candidate'].sudo().with_context(active_test=False).search(
            domain + [('id', 'in', apps.jabjob_candidate_id.ids)])
        apps = apps.filtered(lambda a: a.jabjob_candidate_id in ok)
    if args.get('answered'):
        apps = apps.filtered('answers_date')
    if args.get('min_match'):
        apps = apps.filtered(lambda a: (a.match_score or 0) >= int(args['min_match']))
    if args.get('label_id'):
        apps = apps.filtered(lambda a: int(args['label_id']) in a.jabjob_label_ids.ids)
    if args.get('min_score'):
        Card = request.env['jabjob.scorecard'].sudo()
        apps = apps.filtered(lambda a: (Card.summary(a.scorecard_ids)['average'] or 0) >= float(args['min_score']))
    sort = args.get('sort')
    if sort == 'newest':
        apps = apps.sorted('create_date', reverse=True)
    elif sort == 'match':
        apps = apps.sorted(lambda a: a.match_score or 0, reverse=True)
    elif sort == 'score':
        apps = apps.sorted(lambda a: (sum(a.scorecard_ids.mapped('overall')) / len(a.scorecard_ids))
                           if a.scorecard_ids else 0, reverse=True)
    return apps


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
        Msg.create({'job_id': job.id, 'author': 'employer', 'body': message[:8000]})
        result = ai.job_chat(request.env(su=True), job, Msg.history(job))
        ai.apply_job_card(request.env(su=True), job, result.get('job') or {})
        if job.name != 'New job' and not (result.get('job') or {}).get('description'):
            # the offline assistant: the employer's own words when they gave a full description, else from the card
            if len(message.split()) >= 40:
                job.jabjob_use_own_description(message)
            else:
                job.jabjob_write_description(use_ai=False)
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
            vals['name'] = str(data['title']).strip()[:120]
        env = request.env
        if 'category_id' in data:
            vals['category_id'] = env['jabjob.category'].sudo().browse(int(data['category_id'] or 0)).exists().id or False
        if 'role_id' in data:
            vals['jabjob_role_id'] = env['jabjob.role'].sudo().browse(int(data['role_id'] or 0)).exists().id or False
        if 'area_id' in data:
            vals['area_id'] = env['jabjob.area'].sudo().browse(int(data['area_id'] or 0)).exists().id or False
        for key, options in (('career_level', CAREER_LEVEL), ('education_level', EDUCATION_LEVEL),
                             ('workplace', WORKPLACE), ('availability', AVAILABILITY), ('min_experience', EXPERIENCE),
                             ('pay_period', PAY_PERIOD)):
            if key in data:
                vals[key] = data[key] if data[key] in dict(options) else False
        for key in ('years_min', 'years_max'):
            if key in data:
                vals[key] = max(0, min(int(data[key] or 0), 40))
        for key in ('pay_min', 'pay_max'):
            if key in data:
                vals[key] = max(0.0, float(data[key] or 0))
        if data.get('pay_currency'):
            currency = env['res.currency'].sudo().with_context(active_test=False).search(
                [('name', '=', str(data['pay_currency']).upper())], limit=1)
            if currency:
                vals['pay_currency_id'] = currency.id
        for key in ('benefits', 'requirements'):
            if key in data:
                items = data[key] if isinstance(data[key], list) else str(data[key] or '').splitlines()
                vals[key] = '\n'.join(str(i).strip()[:120] for i in items if str(i).strip())[:3000] or False
        if 'description' in data:
            vals['description'] = str(data['description'] or '')[:6000] or False
        for key in ('confidential', 'hide_pay'):
            if key in data:
                vals[key] = bool(data[key])
        for key in ('close_date', 'start_by'):
            if key in data:
                try:
                    vals[key] = fields.Date.to_date(data[key]) if data[key] else False
                except ValueError as exc:
                    raise ApiError('Use a date like 2027-01-31.') from exc
        if 'skill_ids' in data:
            vals['jabjob_skill_ids'] = [(6, 0, env['jabjob.skill'].sudo().browse(to_ids(data['skill_ids'])).exists().ids)]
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
        if 'headcount' in vals:
            vals['no_of_recruitment'] = vals['headcount']
        job.write(vals)
        if 'languages' in data:
            job.language_req_ids.unlink()
            for item in data['languages'] or []:
                lang = env['jabjob.language'].sudo().browse(int(item.get('language_id') or 0)).exists()
                if lang and item.get('min_level') in ('basic', 'conversational', 'fluent', 'native'):
                    env['jabjob.job.language'].sudo().create(
                        {'job_id': job.id, 'language_id': lang.id, 'min_level': item['min_level']})
        if 'questions' in data:
            texts = [q.strip() for q in data['questions'] or [] if isinstance(q, str) and q.strip()]
            if not texts:
                raise ApiError('Keep at least one question.')
            job.jabjob_set_questions(texts[:5])
        if not job.jabjob_role_id and not job.category_id and 'title' in data:
            job.category_id = env.ref('jabjob.cat_other')   # a job needs a role or a category to be published
        return {'job': _job_detail(job)}

    @route('/employer/jobs/<int:job_id>/write', methods=['POST'])
    @api
    def job_write_slide(self, job_id):
        """Write one slide of the job: the description changed as the employer asks, or a video question.
        Nothing is saved here: the employer sees the text first and can still change it."""
        job = employer_job(job_id)
        data = body()
        note = str(data.get('note') or '').strip()[:4000]
        text = str(data.get('text') or '').strip()[:6000]
        _limit('job_slide', request.env.user.id, 60)
        env = request.env(su=True)
        if data.get('part') == 'question':
            others = [str(q) for q in data.get('others') or []][:5]
            out = ai.write_question(env, job, note, text, others)
        elif not text:
            out = ai.write_description(env, job)
        elif note:
            out = ai.rewrite_description(env, job, text, note)
        else:
            raise ApiError('Say what to change.')
        if not out:
            raise ApiError('The assistant is not available right now. Please change the text yourself.', 503, 'ai_off')
        return {'text': out}

    @route('/employer/dictate', methods=['GET', 'POST'])
    @api
    def employer_dictate(self):
        """The employer talks instead of typing on the job slides."""
        employer_org()
        return dictation(f'employer-{request.env.user.id}')

    @route('/employer/jobs/<int:job_id>/description', methods=['POST'])
    @api
    def job_description(self, job_id):
        """Write the job description for a job that has none (older jobs, or after clearing it)."""
        job = employer_job(job_id)
        job.jabjob_write_description()
        return {'job': _job_detail(job)}

    @route('/employer/jobs/<int:job_id>/duplicate', methods=['POST'])
    @api
    def duplicate(self, job_id):
        """Post the same job again: a new draft with the same card and questions."""
        job = employer_job(job_id)
        new = job.sudo().copy({'name': job.name, 'jabjob_state': 'draft', 'employer_user_id': request.env.user.id,
                               'close_date': False, 'job_video_id': job.job_video_id.id})
        for q in job.question_ids:
            q.copy({'job_id': new.id})
        for lang in job.language_req_ids:
            lang.copy({'job_id': new.id})
        return {'job': _job_detail(new)}

    # -- job video (the hiring manager presents the job) ---------------
    @route('/employer/jobs/<int:job_id>/video', methods=['POST'])
    @api
    def job_video_create(self, job_id):
        job = employer_job(job_id)
        data = body()
        video = request.env['jabjob.video'].sudo().create({
            'kind': 'job', 'job_id': job.id, 'language_code': (data.get('language_code') or 'en')[:5],
            'mime_type': video_type(data.get('mime_type')), 'script': data.get('script') or False})
        return {'video': video.to_api(for_candidate=True), 'upload': video.upload_instructions()}

    @route('/employer/jobs/<int:job_id>/video/<int:video_id>/complete', methods=['POST'])
    @api
    def job_video_complete(self, job_id, video_id):
        job = employer_job(job_id)
        video = request.env['jabjob.video'].sudo().browse(video_id).exists()
        if not video or video.job_id != job or video.kind != 'job' or video.state == 'deleted':
            raise NotFound()
        duration = float(body().get('duration') or 0)
        if duration > 95:
            raise ApiError('Job videos can be up to 90 seconds.')
        video.mark_uploaded(duration=duration)
        video.action_publish()
        old = job.job_video_id
        job.job_video_id = video
        if old and old != video and not request.env['hr.job'].sudo().search_count(
                [('job_video_id', '=', old.id), ('id', '!=', job.id)]):
            old.action_delete()
        return {'job': _job_detail(job)}

    @route('/employer/jobs/<int:job_id>/video/delete', methods=['POST'])
    @api
    def job_video_delete(self, job_id):
        job = employer_job(job_id)
        old = job.job_video_id
        job.job_video_id = False
        if old and not request.env['hr.job'].sudo().search_count([('job_video_id', '=', old.id)]):
            old.action_delete()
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
        apps = request.env['hr.applicant'].sudo().with_context(active_test=False).search(
            [('job_id', '=', job.id), ('jabjob_candidate_id', 'in', [r[0].id for r in rows])])
        by_cand = {a.jabjob_candidate_id.id: a for a in apps}
        invited = set(request.env['jabjob.job.invite'].sudo().search(
            [('job_id', '=', job.id), ('candidate_id', 'in', [r[0].id for r in rows])]).candidate_id.ids)
        for cand, _score, _reasons, applied in rows:
            card = Candidate.card_for_employer(cand.with_context(**lang_ctx), job.with_context(**lang_ctx))
            card['applied'] = applied
            app = by_cand.get(cand.id)
            card['super'] = bool(app and app.jabjob_super)
            card['invited'] = cand.id in invited
            # answers sent for this job's questions: one more story each on the card
            card['answers'] = app.jabjob_answers_api() if app else []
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
        request.env['jabjob.vesume.view'].log(job.employer_id, cand, job=job, source='deck')
        # "It's a match": the employer said yes to someone who had applied (or was invited and applied)
        match = bool(swipe.direction == 'right' and app and not swipe.created_applicant
                     and app.jabjob_origin == 'applied')
        return {'swipe_id': swipe.id, 'applicant_id': app.id if app else None, 'direction': swipe.direction,
                'match': match,
                # came through the screening link: the answers are already in, nothing to send
                'answered': bool(app and app.jabjob_screening and app.answers_date)}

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
        apps = filter_applicants(apps, kw)
        return {'applicants': [_with_contact(a, a.to_api_employer()) for a in apps], 'total': len(apps)}

    # -- team scorecards and labels -------------------------------------
    @route('/employer/applicants/<int:app_id>/scorecard', methods=['POST'])
    @api
    def scorecard(self, app_id):
        """Each team member scores a candidate once (and can change it). Viewers can score too."""
        app = employer_applicant(app_id)
        data = body()

        def score(key, required=False):
            try:
                val = int(data.get(key) or 0)
            except (TypeError, ValueError):
                val = 0
            if required and not 1 <= val <= 5:
                raise ApiError('Give an overall score from 1 to 5.')
            return val if 1 <= val <= 5 else 0
        vals = {'overall': score('overall', True), 'communication': score('communication'),
                'skills': score('skills'), 'fit': score('fit'),
                'recommend': data.get('recommend') if data.get('recommend') in ('yes', 'maybe', 'no') else False,
                'note': str(data.get('note') or '').strip()[:2000] or False}
        Card = request.env['jabjob.scorecard'].sudo()
        card = Card.search([('applicant_id', '=', app.id), ('user_id', '=', request.env.user.id)], limit=1)
        if card:
            card.write(vals)
        else:
            Card.create(dict(vals, applicant_id=app.id, user_id=request.env.user.id))
        return {'applicant': _with_contact(app, app.to_api_employer())}

    @route('/employer/labels')
    @api
    def labels(self):
        org = employer_org()
        return {'labels': request.env['jabjob.label'].sudo().search([('org_id', '=', org.id)]).to_api()}

    @route('/employer/labels', methods=['POST'])
    @api
    def label_create(self):
        org = employer_org()
        data = body()
        name = str(data.get('name') or '').strip()[:30]
        if not name:
            raise ApiError('Name the label.')
        Label = request.env['jabjob.label'].sudo()
        label = Label.search([('org_id', '=', org.id), ('name', '=ilike', name)], limit=1) or Label.create(
            {'org_id': org.id, 'name': name, 'color': int(data.get('color') or 0) % 12})
        return {'label': label.to_api()[0]}

    @route('/employer/labels/<int:label_id>/delete', methods=['POST'])
    @api
    def label_delete(self, label_id):
        org = employer_org()
        request.env['jabjob.label'].sudo().search([('id', '=', label_id), ('org_id', '=', org.id)]).unlink()
        return {'ok': True}

    @route('/employer/applicants/<int:app_id>/labels', methods=['POST'])
    @api
    def applicant_labels(self, app_id):
        app = employer_applicant(app_id)
        org = app.job_id.employer_id
        labels = request.env['jabjob.label'].sudo().search(
            [('id', 'in', to_ids(body().get('label_ids'))), ('org_id', '=', org.id)])
        app.jabjob_label_ids = [(6, 0, labels.ids)]
        return {'applicant': _with_contact(app, app.to_api_employer())}

    @route('/employer/jobs/<int:job_id>/questions/send', methods=['POST'])
    @api
    def send_questions(self, job_id):
        job = employer_job(job_id)
        data = body()
        apps = self._job_apps(job, data.get('applicant_ids'))
        if data.get('questions'):
            texts = [q.strip() for q in data['questions'] if isinstance(q, str) and q.strip()]
            if texts:
                job.jabjob_set_questions(texts[:5])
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
        had_times = bool(job.jabjob_free_slots())
        for item in body().get('slots') or []:
            start = fields.Datetime.to_datetime(item.get('start'))
            if not start or start < fields.Datetime.now():
                raise ApiError('Each slot needs a start time in the future.')
            Slot.create({'job_id': job.id, 'start': start,
                         'duration_minutes': min(max(int(item.get('duration_minutes') or 30), 5), 480),
                         'mode': item.get('mode') if item.get('mode') in ('in_person', 'video') else 'in_person',
                         'location': str(item.get('location') or '')[:500] or False})
        if not had_times and job.jabjob_free_slots():
            job.jabjob_waiting_for_times().jabjob_tell_new_times()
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
            raise ApiError('Add interview slots first, so candidates can pick a time.', 400, 'no_slots')
        apps = self._job_apps(job, body().get('applicant_ids'))
        apps.jabjob_invite_round2()
        return {'applicants': [_with_contact(a, a.to_api_employer()) for a in apps]}

    @route('/employer/applicants/<int:app_id>/decide', methods=['POST'])
    @api
    def decide(self, app_id):
        app = employer_applicant(app_id)
        if not app.active:
            raise ApiError('This candidate is no longer in the running.')
        data = body()
        app.jabjob_decide(bool(data.get('hired')), reason=data.get('reason'))
        return {'applicant': _with_contact(app, app.to_api_employer())}

    @route('/employer/bulk/reject', methods=['POST'])
    @api
    def bulk_reject(self):
        """Mass hiring helper: reject many applicants at once."""
        employer_org()
        ids = to_ids(body().get('applicant_ids'))
        apps = request.env['hr.applicant'].sudo()
        for app_id in ids:
            apps |= employer_applicant(app_id)
        apps = apps.filtered(lambda a: a.active and a.jabjob_status != 'hired')
        apps.jabjob_reject(reason=body().get('reason'))
        return {'rejected': apps.ids}

    @route('/employer/jobs/<int:job_id>/finish', methods=['POST'])
    @api
    def finish(self, job_id):
        """The team is complete: close the job and tell everyone still waiting that the position is filled."""
        job = employer_job(job_id)
        waiting = job.jabjob_still_waiting()
        waiting.jabjob_reject(reason='position_filled')
        if job.jabjob_state == 'published':
            job.action_jabjob_close()
        return {'job': _job_detail(job), 'told': len(waiting)}

    @route('/employer/applicants/<int:app_id>/bring-back', methods=['POST'])
    @api
    def bring_back(self, app_id):
        app = employer_applicant(app_id)
        app.jabjob_bring_back()
        return {'applicant': _with_contact(app, app.to_api_employer())}

    def _job_apps(self, job, ids):
        ids = to_ids(ids)
        if not ids:
            raise ApiError('Pick at least one candidate.')
        apps = request.env['hr.applicant'].sudo().with_context(active_test=False).browse(ids).exists()
        if len(apps) != len(set(ids)) or apps.job_id != job:
            raise NotFound()
        return apps
