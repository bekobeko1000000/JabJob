"""Employer dashboard, pipeline board, company page and hiring team."""
import base64
import os
from datetime import timedelta

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.exceptions import UserError
from odoo.http import request

from .candidate import set_photo
from .common import ApiError, api, body, employer_applicant, employer_job, employer_org, image_data, route

PIPELINE = ['sent', 'shortlisted', 'answer_questions', 'answers_sent', 'round2', 'offer', 'hired', 'not_selected']


def _app_base():
    """Base of links that people share or receive (jabjobs.com in production), see services/links.py."""
    from ..services.links import share_base
    return share_base(request.env)


def _photo(partner):
    return f'/api/jabjob/public/photo/{partner.id}' if partner and partner.image_128 else None


def _apps(org, domain=()):
    return request.env['hr.applicant'].sudo().with_context(active_test=False).search(
        [('job_id.employer_id', '=', org.id), ('job_id.is_jabjob', '=', True)] + list(domain))


def _pipeline_card(app):
    cand = app.jabjob_candidate_id
    return {
        'id': app.id,
        'name': app.partner_name or (cand and cand.name) or '',
        'photo': _photo(app.partner_id),
        'headline': cand.headline or '' if cand else '',
        'status': app.jabjob_status,
        'match_score': app.match_score,
        'rating': app.employer_rating,
        'origin': app.jabjob_origin,
        'date': fields.Datetime.to_string(app.write_date),
        'has_answers': bool(app.answers_date),
        'questions_expired': app.jabjob_questions_expired(),
        'screening_open': app.jabjob_screening_open(),
        'slot': app._jj_slot_api(),
        'withdrawn': bool(app.withdrawn_date),
        'labels': app.jabjob_label_ids.to_api(),
        'score': request.env['jabjob.scorecard'].sudo().summary(app.scorecard_ids)['average'],
    }


FUNNEL = {'new': ('sent',), 'shortlisted': ('shortlisted', 'answer_questions', 'answers_sent'),
          'interview': ('round2', 'offer'), 'hired': ('hired',)}


def _dash_job(job, apps):
    mine = apps.filtered(lambda a: a.job_id == job)
    live = mine.filtered('active')
    cover = None
    if job.job_video_id and job.job_video_id.state in ('uploaded', 'published'):
        cover = job.job_video_id.thumb_url()
    elif job.employer_id.jabjob_photo_ids:
        cover = job.employer_id.jabjob_photo_ids[:1].to_api()[0]['url']
    return {
        'id': job.id, 'title': job.name, 'state': job.jabjob_state, 'applicants': len(mine),
        'cover': cover, 'area': job.area_id.display_name or '',
        'funnel': {k: len(live.filtered(lambda a, v=v: a.jabjob_status in v)) for k, v in FUNNEL.items()},
        'new_today': len(mine.filtered(lambda a: a.create_date >= fields.Datetime.now() - timedelta(days=1))),
    }


def _next_up(app):
    cand = app.jabjob_candidate_id
    video = cand and (cand.vesume_for_role(app.job_id.jabjob_role_id) or cand.best_vesume_id)
    return {
        'id': app.id, 'job_id': app.job_id.id, 'job': app.job_id.name,
        'name': app.partner_name or (cand and cand.name) or '',
        'photo': _photo(app.partner_id),
        'thumb': video.thumb_url() if video and video.state in ('uploaded', 'published') else None,
        'headline': (cand.headline or '') if cand else '',
        'match_score': app.match_score, 'super': bool(app.jabjob_super),
        'area': cand.area_id.display_name if cand and cand.area_id else '',
    }


def company_api(org, public=False):
    org.jabjob_ensure_slug()
    jobs = request.env['hr.job'].sudo().search(
        [('employer_id', '=', org.id), ('is_jabjob', '=', True), ('jabjob_state', '=', 'published')],
        order='create_date desc')
    from .public import _public_job
    data = {
        'id': org.id,
        'name': org.name,
        'slug': org.jabjob_slug,
        'logo': _photo(org),
        'about': org.jabjob_about or '',
        'industry': org.jabjob_industry or '',
        'size': org.jabjob_size or '',
        'website': org.website or '',
        'city': org.city or '',
        'verified': bool(org.jabjob_verified),
        'top': bool(org.jabjob_top_employer),
        'photos': org.jabjob_photo_ids.to_api(),
        'jobs': [_public_job(j) for j in jobs if not j.confidential],
        'benefits': [b.strip() for b in (org.jabjob_benefits or '').splitlines() if b.strip()],
        'founded': org.jabjob_founded or None,
        'locations': org.jabjob_locations or '',
        'social': {'linkedin': org.jabjob_linkedin or '', 'facebook': org.jabjob_facebook or '',
                   'instagram': org.jabjob_instagram or ''},

        'hires': len(_apps(org, [('hired_date', '!=', False)])),
    }
    if hasattr(org, 'jabjob_rating_summary'):
        data['rating'] = org.jabjob_rating_summary()
    return data


class JabjobEmployerExtraApi(http.Controller):

    # -- dashboard ------------------------------------------------------------------
    @route('/employer/dashboard')
    @api
    def dashboard(self):
        org = employer_org()
        now = fields.Datetime.now()
        Job = request.env['hr.job'].sudo().with_context(active_test=False)
        jobs = Job.search([('employer_id', '=', org.id), ('is_jabjob', '=', True)], order='create_date desc')
        open_jobs = jobs.filtered(lambda j: j.jabjob_state == 'published')
        apps = _apps(org)
        active = apps.filtered('active')
        week = now - timedelta(days=7)
        to_review = active.filtered(lambda a: a.jabjob_status == 'sent' and not a.swipe
                                    and not a.jabjob_screening_open())
        answers = active.filtered(lambda a: a.jabjob_status == 'answers_sent')
        slots = request.env['jabjob.slot'].sudo().search(
            [('job_id', 'in', jobs.ids), ('applicant_id', '!=', False), ('start', '>=', now - timedelta(hours=1))],
            order='start', limit=5)
        todo = []
        for job in open_jobs:
            n = len(to_review.filtered(lambda a: a.job_id == job))
            if n:
                todo.append({'kind': 'review', 'job_id': job.id, 'job': job.name, 'count': n})
        for job in jobs:
            n = len(answers.filtered(lambda a: a.job_id == job))
            if n:
                todo.append({'kind': 'answers', 'job_id': job.id, 'job': job.name, 'count': n})
        for job in jobs:
            mine = active.filtered(lambda a: a.job_id == job)
            late = len(mine.filtered(lambda a: a.jabjob_questions_expired()))
            if late:
                todo.append({'kind': 'no_answers', 'job_id': job.id, 'job': job.name, 'count': late})
            no_time = mine and not job.jabjob_free_slots() and len(job.jabjob_waiting_for_times())
            if no_time:
                todo.append({'kind': 'slots', 'job_id': job.id, 'job': job.name, 'count': no_time})
            hired = len(mine.filtered(lambda a: a.jabjob_status == 'hired'))
            if job.jabjob_state == 'closed' and hired and hired >= (job.headcount or 1):
                waiting = len(job.jabjob_still_waiting())
                if waiting:
                    todo.append({'kind': 'filled', 'job_id': job.id, 'job': job.name, 'count': waiting})
        for job in jobs.filtered(lambda j: j.jabjob_state == 'pending')[:1]:
            if org.jabjob_verify_state != 'pending':
                todo.append({'kind': 'verify', 'job_id': job.id, 'job': job.name, 'count': 0})
        drafts = jobs.filtered(lambda j: j.jabjob_state == 'draft')
        for job in drafts[:2]:
            todo.append({'kind': 'draft', 'job_id': job.id, 'job': job.name, 'count': 0})
        # Applicants per day, last 14 days, for the little chart
        days = []
        for i in range(13, -1, -1):
            d = (now - timedelta(days=i)).date()
            days.append({'day': fields.Date.to_string(d),
                         'count': len(apps.filtered(lambda a: a.create_date.date() == d))})
        recent = apps.sorted(lambda a: a.create_date, reverse=True)[:6]
        return {
            'company': {'name': org.name, 'logo': _photo(org), 'verified': bool(org.jabjob_verified),
                        'slug': org.jabjob_ensure_slug().jabjob_slug,
                        'complete': bool(org.jabjob_about and org.image_128)},
            'stats': {
                'open_jobs': len(open_jobs),
                'new_applicants': len(apps.filtered(lambda a: a.create_date >= week)),
                'to_review': len(to_review),
                'shortlisted': len(active.filtered(lambda a: a.jabjob_status in (
                    'shortlisted', 'answer_questions', 'answers_sent', 'round2', 'offer'))),
                'interviews': len(slots),
                'hired': len(apps.filtered(lambda a: a.hired_date and a.hired_date >= now - timedelta(days=30))),
            },
            'todo': todo[:6],
            'review_faces': [{'name': a.partner_name, 'photo': _photo(a.partner_id)}
                             for a in to_review.sorted('create_date', reverse=True)[:4]],
            'interviews': [dict(s.to_api(), job=s.job_id.name, candidate=s.applicant_id.partner_name,
                                applicant_id=s.applicant_id.id) for s in slots],
            'recent': [dict(_pipeline_card(a), job=a.job_id.name, job_id=a.job_id.id) for a in recent],
            'chart': days,
            'jobs': [_dash_job(j, apps) for j in jobs[:8]],
            # the next Vesumes to swipe, shown as a card stack on the home screen
            'next_up': [_next_up(a) for a in to_review.sorted(
                lambda a: (not a.jabjob_super, -(a.match_score or 0), -a.id))[:5]],
            'week': {'views': request.env['jabjob.vesume.view'].sudo().search_count(
                [('employer_id', '=', org.id), ('create_date', '>=', week)]),
                     'shortlisted': len(apps.filtered(
                         lambda a: a.swipe == 'right' and a.swipe_date and a.swipe_date >= week))},
        }

    # -- pipeline board -------------------------------------------------------------
    @route('/employer/jobs/<int:job_id>/pipeline')
    @api
    def pipeline(self, job_id):
        job = employer_job(job_id)
        apps = request.env['hr.applicant'].sudo().with_context(active_test=False).search(
            [('job_id', '=', job.id)], order='employer_rating desc, match_score desc, id')
        from .employer import filter_applicants
        apps = filter_applicants(apps, request.httprequest.args)
        cols = {k: [] for k in PIPELINE}
        for app in apps:
            key = 'not_selected' if app.jabjob_status in ('withdrawn', 'offer_declined') else app.jabjob_status
            cols.setdefault(key, []).append(_pipeline_card(app))
        return {
            'job': {'id': job.id, 'title': job.name, 'state': job.jabjob_state,
                    'has_questions': bool(job.question_ids),
                    'pay': job.pay_max or job.pay_min or None, 'pay_period': job.pay_period,
                    'place': job.area_id.display_name or None,
                    'free_slots': len(job.slot_ids.filtered(
                        lambda s: not s.applicant_id and s.start > fields.Datetime.now()))},
            'columns': [{'key': k, 'cards': cols[k]} for k in PIPELINE],
        }

    @route('/employer/applicants/<int:app_id>/move', methods=['POST'])
    @api
    def move(self, app_id):
        """Move a card on the pipeline board. Each move is the same step as in the other screens."""
        app = employer_applicant(app_id)
        to = body().get('to')
        status = app.jabjob_status
        if to == status:
            return {'card': _pipeline_card(app)}
        if status == 'not_selected' and to == 'shortlisted':
            app.jabjob_bring_back()
            return {'card': _pipeline_card(app)}
        if status == 'hired':
            raise ApiError('This candidate is already hired.')
        if status in ('not_selected', 'withdrawn', 'offer_declined'):
            raise ApiError('This candidate is no longer in the running.')
        if status == 'sent' and to not in ('shortlisted', 'not_selected'):
            raise ApiError('Shortlist new applicants first.')
        try:
            if to == 'shortlisted':
                if status != 'sent':
                    raise ApiError('This candidate is already past the shortlist.')
                app.jabjob_shortlist()
            elif to == 'answer_questions':
                if not app.job_id.question_ids:
                    raise ApiError('Add screening questions to the job first.', 400, 'no_questions')
                app.jabjob_send_questions(hours=body().get('hours'))
            elif to == 'round2':
                if not app.job_id.slot_ids.filtered(
                        lambda s: not s.applicant_id and s.start > fields.Datetime.now()):
                    raise ApiError('Add interview slots first, so candidates can pick a time.', 400, 'no_slots')
                app.jabjob_invite_round2()
            elif to == 'offer':
                # The board sends an offer with the job's pay; details can be edited on the shortlist.
                app.jabjob_make_offer(pay=app.job_id.pay_max or app.job_id.pay_min or 0)
            elif to == 'hired':
                app.jabjob_decide(True)
            elif to == 'not_selected':
                if app.active:
                    app.jabjob_reject(reason=body().get('reason'))
            else:
                raise ApiError('This move is not possible.')
        except UserError as exc:
            raise ApiError(str(exc)) from exc
        return {'card': _pipeline_card(app)}

    # -- company page -----------------------------------------------------------------
    @route('/employer/company')
    @api
    def company(self):
        org = employer_org()
        data = company_api(org)
        data['public_url'] = f'/c/{org.jabjob_slug}'
        data['verification'] = org.jabjob_verification_api()
        return data

    @route('/employer/verification', methods=['POST'])
    @api
    def verification_request(self):
        """Send the company's commercial register number (and optionally a document photo and a
        company email) for JabJob staff to check. Jobs wait until the company is verified."""
        org = employer_org(min_role='owner').sudo()
        data = body()
        number = str(data.get('cr_number') or '').strip()[:40]
        if not number:
            raise ApiError('Enter the commercial register number.')
        vals = {'jabjob_cr_number': number, 'jabjob_verify_state': 'pending',
                'jabjob_verify_email': str(data.get('email') or '').strip()[:120] or False,
                'jabjob_verify_note': False, 'jabjob_verify_date': fields.Datetime.now()}
        doc = data.get('document') or ''
        if doc:
            if not isinstance(doc, str) or not doc.startswith('data:') or ',' not in doc:
                raise ApiError('Send the document as a photo or PDF.')
            raw = doc.split(',', 1)[1]
            if len(raw) > 8 * 1024 * 1024 * 4 // 3:
                raise ApiError('The document is too large (8 MB at most).')
            try:
                base64.b64decode(raw, validate=True)
            except ValueError as exc:
                raise ApiError('The document could not be read.') from exc
            vals['jabjob_verify_doc'] = raw
        if org.jabjob_verified:
            vals.pop('jabjob_verify_state')
        org.write(vals)
        return {'verification': org.jabjob_verification_api()}

    @route('/employer/company', methods=['POST'])
    @api
    def company_update(self):
        org = employer_org().sudo()
        data = body()
        vals = {}
        if 'name' in data and (data['name'] or '').strip():
            vals['name'] = data['name'].strip()[:120]
            if org.jabjob_verified and vals['name'] != org.name:
                # The tick was given for this name after looking at the papers
                raise ApiError('Your company is verified under this name. To change it, contact support.',
                               400, 'verified_name')
        for key, field in (('about', 'jabjob_about'), ('industry', 'jabjob_industry'),
                           ('website', 'website'), ('city', 'city'), ('locations', 'jabjob_locations'),
                           ('linkedin', 'jabjob_linkedin'), ('facebook', 'jabjob_facebook'),
                           ('instagram', 'jabjob_instagram')):
            if key in data:
                vals[field] = (data[key] or '').strip()[:3000] or False
        if 'benefits' in data:
            items = data['benefits'] if isinstance(data['benefits'], list) else str(data['benefits'] or '').splitlines()
            vals['jabjob_benefits'] = '\n'.join(str(i).strip()[:120] for i in items if str(i).strip())[:3000] or False
        if 'founded' in data:
            year = int(data['founded'] or 0)
            vals['jabjob_founded'] = year if 1800 <= year <= fields.Date.today().year else False
        if 'size' in data:
            vals['jabjob_size'] = data['size'] if data['size'] in dict(
                org._fields['jabjob_size'].selection) else False
        if vals:
            org.write(vals)
        if 'logo' in data:
            set_photo(org, data['logo'])
        return self.company()

    @route('/employer/company/photos', methods=['POST'])
    @api
    def company_photo_add(self):
        org = employer_org()
        data = body()
        if len(org.jabjob_photo_ids) >= 12:
            raise ApiError('12 photos at most.')
        raw = image_data(data.get('image'))
        request.env['jabjob.company.photo'].sudo().create(
            {'org_id': org.id, 'image': raw, 'caption': (data.get('caption') or '')[:120]})
        return {'photos': org.jabjob_photo_ids.to_api()}

    @route('/employer/company/photos/<int:photo_id>/delete', methods=['POST'])
    @api
    def company_photo_delete(self, photo_id):
        org = employer_org()
        org.jabjob_photo_ids.filtered(lambda p: p.id == photo_id).sudo().unlink()
        return {'photos': org.jabjob_photo_ids.to_api()}

    @route('/public/company/<string:slug>', auth='public')
    @api
    def public_company(self, slug):
        org = request.env['res.partner'].sudo().search(
            [('jabjob_slug', '=', slug), ('is_company', '=', True)], limit=1)
        if not org:
            raise NotFound()
        data = company_api(org, public=True)
        from .common import current_role
        data['followers'] = request.env['jabjob.follow'].sudo().search_count([('org_id', '=', org.id)])
        if current_role() == 'candidate':
            data['following'] = bool(request.env['jabjob.follow'].sudo().search_count(
                [('org_id', '=', org.id), ('candidate_id.user_id', '=', request.env.user.id)]))
        return data

    @route('/public/company-photo/<int:photo_id>', auth='public')
    def company_photo(self, photo_id, **_kw):
        photo = request.env['jabjob.company.photo'].sudo().browse(photo_id).exists()
        if not photo:
            raise NotFound()
        return request.env['ir.binary']._get_image_stream_from(photo, 'image').get_response(max_age=3600)

    # -- hiring team ----------------------------------------------------------------
    @route('/employer/team')
    @api
    def team(self):
        org = employer_org()
        me = request.env.user.partner_id
        members = org.jabjob_team()
        invites = request.env['jabjob.team.invite'].sudo().search(
            [('org_id', '=', org.id), ('state', '=', 'pending')])
        return {
            'me': {'id': me.id, 'role': me.jabjob_team_role_of()},
            'members': [{'id': m.id, 'name': m.name, 'phone': m.phone or '', 'photo': _photo(m),
                         'role': m.jabjob_team_role_of(), 'me': m == me} for m in members],
            'invites': invites.to_api(),
        }

    @route('/employer/team/invite', methods=['POST'])
    @api
    def team_invite(self):
        org = employer_org('owner')
        data = body()
        request.env['jabjob.subscription'].check_quota(org, 'user')
        try:
            request.env['jabjob.team.invite'].sudo().invite(
                org, data.get('phone'), (data.get('name') or '').strip(), data.get('role') or 'recruiter',
                request.env.user, _app_base())
        except UserError as exc:
            raise ApiError(str(exc)) from exc
        return self.team()

    @route('/employer/team/invites/<int:invite_id>/cancel', methods=['POST'])
    @api
    def team_invite_cancel(self, invite_id):
        org = employer_org('owner')
        request.env['jabjob.team.invite'].sudo().search(
            [('id', '=', invite_id), ('org_id', '=', org.id)]).state = 'cancelled'
        return self.team()

    @route('/employer/team/<int:partner_id>', methods=['POST'])
    @api
    def team_member(self, partner_id):
        """Change a member's role, or remove them from the team ({"remove": true})."""
        org = employer_org('owner')
        member = org.jabjob_team().filtered(lambda m: m.id == partner_id)
        if not member:
            raise NotFound()
        data = body()
        owners = org.jabjob_team().filtered(lambda m: m.jabjob_team_role_of() == 'owner')
        if data.get('remove'):
            if member == request.env.user.partner_id:
                raise ApiError('You cannot remove yourself.')
            # They keep their account and can still look for jobs; they just leave the company.
            member.sudo().write({'parent_id': False, 'jabjob_team_role': False, 'jabjob_role': 'candidate'
                                 if member.jabjob_candidate_ids else 'employer'})
        else:
            role = data.get('role')
            if role not in ('owner', 'recruiter', 'viewer'):
                raise ApiError('Pick a role.')
            if member in owners and len(owners) == 1 and role != 'owner':
                raise ApiError('The team needs at least one owner.')
            member.sudo().jabjob_team_role = role
        return self.team()
