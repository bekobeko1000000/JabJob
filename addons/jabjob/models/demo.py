"""Demo data: fill the app with fictional companies, jobs, candidates and applications.

    env['jabjob.demo'].action_load(phone='+201001234567')   # phone: optional, your own account
    env['jabjob.demo'].action_remove()

Everything made here carries ``jabjob_demo`` (companies, people, jobs, applications, candidates),
so it can be removed in one go. Demo people never get a WhatsApp, SMS, push or email: the
outbox stores those messages as sent through the 'demo' gateway (see ``is_demo``). With a
phone, the person with that account also gets demo jobs in their own company and demo
applications as a candidate, so their own screens are full too; removing the demo data
takes those away and leaves their account as it was.
"""
import base64
import logging
import os
import random
import re
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..demo import content as C
from ..demo.script import vesume_script
from ..services import ai
from .otp import normalise_phone

_logger = logging.getLogger(__name__)

MEDIA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'demo', 'media')
QUIET = {'jabjob_demo_quiet': True, 'no_mail_to_attendees': True, 'mail_create_nosubscribe': True,
         'mail_create_nolog': True, 'mail_notrack': True, 'tracking_disable': True}
ROLE_ALIAS = {
    'Receptionist': 'role_receptionist', 'Guest Relations': 'role_guest_relations',
    'Medical Receptionist': 'role_medical_receptionist', 'Call Centre Agent': 'role_call_centre',
    'Telesales Agent': 'role_telesales', 'Sales Associate': 'role_sales_associate', 'Cashier': 'role_cashier',
    'Waiter': 'role_waiter', 'Barista': 'role_barista', 'Promoter': 'role_promoter',
    'Event Host': 'role_event_host', 'Actor / Actress': 'role_actor',
}
REASONS = ['position_filled', 'experience', 'language', 'availability', 'pay', 'location']


def demo_phone(n):
    """Cairo landline-style numbers: they cannot receive WhatsApp or SMS."""
    return f'+2023999{n:04d}'


def is_demo(env, partner=None, applicant=None):
    """True when a message must not leave the server (demo data, or while it is being made)."""
    if env.context.get('jabjob_demo_quiet'):
        return True
    if partner and partner.sudo().jabjob_demo:
        return True
    return bool(applicant and applicant.sudo().jabjob_demo)


def _media(name):
    path = os.path.join(MEDIA, name)
    with open(path, 'rb') as f:
        return f.read()


class ResPartner(models.Model):
    _inherit = 'res.partner'
    jabjob_demo = fields.Boolean('Demo data', index=True, copy=False,
                                 help='Made by the demo data loader; removed with it.')


class HrJob(models.Model):
    _inherit = 'hr.job'
    jabjob_demo = fields.Boolean('Demo data', index=True, copy=False)


class HrApplicant(models.Model):
    _inherit = 'hr.applicant'
    jabjob_demo = fields.Boolean('Demo data', index=True, copy=False)


class JabjobCandidate(models.Model):
    _inherit = 'jabjob.candidate'
    jabjob_demo = fields.Boolean('Demo data', index=True, copy=False)


class JabjobDemo(models.AbstractModel):
    _name = 'jabjob.demo'
    _description = 'JabJob demo data'

    # ------------------------------------------------------------------
    @api.model
    def is_loaded(self):
        return bool(self.env['res.partner'].sudo().with_context(active_test=False).search_count(
            [('jabjob_demo', '=', True)], limit=1))

    @api.model
    def action_load(self, phone=None):
        """Create the demo data. Returns a short summary (also logged)."""
        if self.is_loaded():
            raise UserError('Demo data is already loaded. Remove it first to load it again.')
        loader = _Loader(self.sudo().with_context(**QUIET).env, phone)
        summary = loader.run()
        _logger.info('JabJob demo data loaded: %s', summary)
        return summary

    @api.model
    def action_remove(self):
        """Delete every demo record. Real accounts, jobs and applications are not touched."""
        env = self.sudo().with_context(active_test=False, **QUIET).env
        Applicant = env['hr.applicant']
        jobs = env['hr.job'].search([('jabjob_demo', '=', True)])
        cands = env['jabjob.candidate'].search([('jabjob_demo', '=', True)])
        partners = env['res.partner'].search([('jabjob_demo', '=', True)])
        apps = Applicant.search(['|', '|', ('jabjob_demo', '=', True), ('job_id', 'in', jobs.ids),
                                 ('jabjob_candidate_id', 'in', cands.ids)])
        videos = env['jabjob.video'].search(['|', '|', ('candidate_id', 'in', cands.ids),
                                             ('applicant_id', 'in', apps.ids), ('job_id', 'in', jobs.ids)])
        counts = {'companies': len(partners.filtered('is_company')), 'jobs': len(jobs), 'candidates': len(cands),
                  'applications': len(apps), 'videos': len(videos)}
        env['calendar.event'].search([('applicant_id', 'in', apps.ids)]).unlink()
        env['jabjob.slot'].search([('job_id', 'in', jobs.ids)]).write({'event_id': False})
        env['jabjob.notification'].search(['|', ('applicant_id', 'in', apps.ids),
                                           ('partner_id', 'in', partners.ids)]).unlink()
        env['jabjob.inbox'].search(['|', ('applicant_id', 'in', apps.ids), ('job_id', 'in', jobs.ids)]).unlink()
        (videos.attachment_id | videos.thumb_attachment_id).unlink()
        videos.unlink()
        apps.unlink()
        jobs.unlink()
        cands.unlink()
        users = env['res.users'].search([('partner_id', 'in', partners.ids)])
        env['jabjob.inbox'].search([('user_id', 'in', users.ids)]).unlink()
        env['jabjob.push.device'].search([('partner_id', 'in', partners.ids)]).unlink()
        for user in users:
            try:
                with env.cr.savepoint():
                    user.unlink()
            except Exception:  # noqa: BLE001 - keep going: archive what cannot be deleted
                _logger.warning('Could not delete demo user %s, archiving it', user.id)
                user.write({'active': False, 'login': f'demo-removed-{user.id}'})
        for partner in partners.sorted(lambda p: p.is_company):  # people before their companies
            try:
                with env.cr.savepoint():
                    partner.unlink()
            except Exception:  # noqa: BLE001
                _logger.warning('Could not delete demo contact %s, archiving it', partner.id)
                partner.write({'active': False, 'jabjob_role': False, 'phone': False})
        _logger.info('JabJob demo data removed: %s', counts)
        return counts


class _Loader:
    """Builds the demo data with the app's own hiring steps, then spreads the dates out."""

    def __init__(self, env, phone=None):
        self.env = env
        self.phone = phone
        self.rng = random.Random(20261215)
        self.now = fields.Datetime.now()
        self.n_phone = 0
        self.orgs, self.owners, self.jobs, self.cands, self.cand_data = {}, {}, {}, {}, {}
        self.timeline = {}  # applicant id -> {step: datetime}
        self.summary = {}
        self.egp = env.ref('base.EGP')
        if not self.egp.active:
            self.egp.active = True

    # -- helpers -----------------------------------------------------------
    def ref(self, xmlid):
        return self.env.ref(f'jabjob.{xmlid}')

    def next_phone(self):
        self.n_phone += 1
        return demo_phone(self.n_phone)

    def role(self, name):
        if name in ROLE_ALIAS:
            return self.ref(ROLE_ALIAS[name])
        Role = self.env['jabjob.role'].with_context(lang='en_US')
        role = Role.search([('name', '=ilike', name)], limit=1)
        if not role:
            raise UserError(f'Demo data: no role or job title named "{name}".')
        return role

    def lang(self, code):
        return self.ref(f'lang_{code}')

    def ago(self, days, hours=0):
        return self.now - timedelta(days=days, hours=hours)

    def attach(self, record, filename, mimetype):
        return self.env['ir.attachment'].create({
            'name': filename, 'raw': _media(filename), 'mimetype': mimetype,
            'res_model': record._name, 'res_id': record.id})

    def make_video(self, vals, media_key):
        """A finished video from demo/media (already MP4 with a thumbnail)."""
        video = self.env['jabjob.video'].create(dict(vals, storage_backend='local', mime_type='video/mp4',
                                                     processing_state='done', processed_date=self.now))
        att = self.attach(video, f'{media_key}.mp4', 'video/mp4')
        thumb = self.attach(video, f'{media_key}.jpg', 'image/jpeg')
        video.write({'attachment_id': att.id, 'thumb_attachment_id': thumb.id, 'size_bytes': att.file_size,
                     'storage_key': f'demo/{media_key}.mp4'})
        return video

    # -- run -----------------------------------------------------------------
    def run(self):
        self.make_companies()
        self.make_jobs(C.JOBS)
        self.make_candidates()
        self.make_applications()
        self.make_candidate_extras()
        if self.phone:
            self.make_for_user(self.phone)
        self.spread_dates()
        self.summary.update({
            'companies': len(self.orgs), 'jobs': len(self.jobs), 'candidates': len(self.cands),
            'applications': self.env['hr.applicant'].with_context(active_test=False).search_count(
                [('jabjob_demo', '=', True)]),
        })
        return self.summary

    # -- companies ---------------------------------------------------------
    def make_companies(self):
        Users = self.env['res.users']
        for c in C.COMPANIES:
            user = Users.jabjob_signup(self.next_phone(), 'employer', c['owner'], company_name=c['name'],
                                       lang='ar' if c['owner_ar'] else None)
            person = user.partner_id
            org = person.commercial_partner_id
            area = self.ref(c['area'])
            org.write({
                'jabjob_demo': True, 'jabjob_verified': True, 'jabjob_top_employer': c['top'],
                'jabjob_industry': c['industry'], 'jabjob_size': c['size'], 'jabjob_founded': c['founded'],
                'jabjob_about': c['about'], 'jabjob_benefits': c['benefits'], 'jabjob_locations': c['locations'],
                'jabjob_cr_number': f'DEMO-{1000 + len(self.orgs)}', 'city': area.city,
                'image_1920': base64.b64encode(_media(f"logo-{c['key']}.png")),
                'website': False, 'comment': 'JabJob demo company (fictional).',
            })
            org.jabjob_ensure_slug()
            person.write({'jabjob_demo': True, 'function': 'HR Manager' if not c['owner_ar'] else 'مديرة الموارد البشرية'})
            self.env['jabjob.subscription'].extend(org, self.ref(c['plan']), 1)
            for name, color in C.LABELS:
                self.env['jabjob.label'].create({'org_id': org.id, 'name': name, 'color': color})
            if c['key'] in ('horizon', 'nilecrest'):  # a second recruiter on the team
                phone = self.next_phone()
                self.env['jabjob.team.invite'].create({'org_id': org.id, 'phone': phone, 'name': 'Sara Mounir',
                                                       'role': 'recruiter', 'invited_by_id': user.id})
                member = Users.jabjob_signup(phone, 'employer', 'Sara Mounir')
                member.partner_id.jabjob_demo = True
            self.orgs[c['key']] = org
            self.owners[c['key']] = user

    # -- jobs ------------------------------------------------------------
    def make_jobs(self, specs, org=None, owner=None):
        made = []
        for j in specs:
            org_j = org or self.orgs[j['company']]
            owner_j = owner or self.owners[j['company']]
            role = self.role(j['role'])
            company = next((c for c in C.COMPANIES if c['key'] == j.get('company')), None)
            posted = self.ago(j['days'], self.rng.randint(1, 9))
            state = j.get('state', 'published')
            vals = {
                'name': j['title'], 'is_jabjob': True, 'jabjob_demo': True, 'employer_id': org_j.id,
                'radius_km': 60, 'pay_currency_id': self.egp.id,
                'employer_user_id': owner_j.id, 'jabjob_role_id': role.id,
                'category_id': (role.category_id or (company and self.ref(company['category'])) or
                                self.ref('cat_other')).id,
                'jabjob_skill_ids': [(6, 0, role.skill_ids[:3].ids)], 'area_id': self.ref(j['area']).id,
                'availability': j['availability'], 'pay_min': j['pay'][0], 'pay_max': j['pay'][1],
                'pay_period': j.get('period', 'month'), 'career_level': j['level'], 'education_level': j['edu'],
                'years_min': j['years'][0], 'years_max': j['years'][1], 'workplace': j.get('workplace', 'onsite'),
                'headcount': j['headcount'], 'shift_notes': j['shift'], 'requirements': j['reqs'],
                'benefits': company['benefits'] if company else 'Medical insurance\nSocial insurance',
                'description': f"<p>{j['desc']}</p>", 'vesume_prompt': role.vesume_prompt or False,
                'min_experience': '1to3' if j['years'][0] >= 1 else 'none',
                'jabjob_state': state, 'jabjob_published_date': posted,
                'close_date': (posted + timedelta(days=45)).date(),
                'question_ids': [(0, 0, {'text': q, 'sequence': i, 'max_seconds': 90})
                                 for i, q in enumerate(C.Q[j['qs']])],
                'language_req_ids': [(0, 0, {'language_id': self.lang(code).id, 'min_level': lvl})
                                     for code, lvl in j['langs']],
            }
            if 'is_published' in self.env['hr.job']._fields:
                vals['is_published'] = state == 'published'
            if role.is_casting:
                vals.update(casting_approved=True, casting_age_min=20, casting_age_max=35)
            job = self.env['hr.job'].create(vals)
            self.jobs[j['key']] = job
            made.append(job)
            # the job chat the employer had with the assistant
            Msg = self.env['jabjob.chat.message']
            Msg.create({'job_id': job.id, 'author': 'employer', 'body': f"I need a {j['title']} in "
                        f"{self.ref(j['area']).name}, {j['pay'][0]:,.0f} to {j['pay'][1]:,.0f} EGP."})
            Msg.create({'job_id': job.id, 'author': 'assistant',
                        'body': 'Done. I added the skills, languages and video questions. Have a look and publish.'})
        return made

    # -- candidates --------------------------------------------------------
    def make_candidates(self):
        Users = self.env['res.users']
        for i, d in enumerate(C.CANDIDATES):
            user = Users.jabjob_signup(self.next_phone(), 'candidate', d['name'],
                                       lang='ar' if d['lang'] == 'ar' else None)
            cand = self.env['jabjob.candidate'].search([('user_id', '=', user.id)], limit=1)
            user.partner_id.write({'jabjob_demo': True, 'comment': 'JabJob demo candidate (fictional).'})
            roles = self.env['jabjob.role'].browse([self.role(r).id for r in d['roles']])
            skills = roles.skill_ids[:4]
            vals = {
                'jabjob_demo': True, 'role_ids': [(6, 0, roles.ids)], 'skill_ids': [(6, 0, skills.ids)],
                'area_id': self.ref(d['area']).id, 'availability': d['avail'], 'experience': d['exp'],
                'pay_min': d['pay'][0], 'pay_max': d['pay'][1], 'pay_period': d.get('pay_period', 'month'),
                'career_level': d['level'], 'years_experience': d['years'], 'headline': d['headline'],
                'job_titles': ', '.join(r.split(' / ')[0] for r in d['roles']),
                'category_ids': [(6, 0, roles.category_id.ids)], 'workplace': d.get('workplace', 'any'),
                'job_status': 'open' if i % 5 == 4 else 'active', 'education_level': d['edu'][0],
                'birth_year': d['born'], 'nationality_id': self.env.ref('base.eg').id,
                'military_status': d.get('military') or (False if d['g'] == 'female' else 'not_required'),
                'driving_licence': bool(d.get('driving') or d.get('car')), 'has_car': bool(d.get('car')),
                'gender': d['g'], 'consent_date': self.ago(60 - i), 'currency_id': self.egp.id,
                'start_date': (self.now + timedelta(days=self.rng.randint(0, 20))).date(),
                'language_line_ids': [(0, 0, {'language_id': self.lang(code).id, 'level': lvl})
                                      for code, lvl in d['langs']],
                'education_ids': [(0, 0, {'level': d['edu'][0], 'school': d['edu'][1],
                                          'field_of_study': d['edu'][2], 'year': d['edu'][3]})],
                'experience_ids': [(0, 0, {
                    'title': w[0], 'company': w[1], 'summary': w[4] or False,
                    'date_start': fields.Date.to_date(f'{w[2]}-0{1 + k % 9}-01'),
                    'date_end': fields.Date.to_date(f'{w[3]}-12-01') if w[3] else False,
                    'is_current': not w[3], 'category_id': roles[:1].category_id.id or False,
                }) for k, w in enumerate(d['work'])],
            }
            if d.get('gender_cast'):
                vals.update(playing_age_min=19, playing_age_max=28, height_cm=d.get('height'), look=d.get('look'),
                            accents='Cairene, Alexandrian')
            if d.get('featured'):
                vals['featured_until'] = self.now + timedelta(days=20)
            cand.write(vals)
            self.make_vesume(cand, d, roles[:1])
            self.cands[d['key']] = cand
            self.cand_data[d['key']] = d

    def make_vesume(self, cand, d, role):
        script = vesume_script(C, d)
        lang = 'ar' if d['lang'] == 'ar' else 'en'
        duration = 30.0 + len(script.split()) % 12
        hints = ai.communication_hints(script, duration, lang=lang, source='script', kind='vesume')
        segments = ai.segments_from_script(script, duration)
        vals = dict(hints)
        vals.update({
            'candidate_id': cand.id, 'kind': 'vesume', 'role_id': role.id, 'state': 'published', 'script': script,
            'language_code': lang, 'duration': duration, 'transcript': script, 'transcript_source': 'script',
            'captions_vtt': ai.to_vtt(segments), 'feedback_private': ai.private_feedback(hints, 'vesume'),
            'published_date': self.ago(30), 'take_count': self.rng.randint(1, 4),
        })
        video = self.make_video(vals, f"{d['key']}-vesume")
        cand.main_vesume_id = video.id
        for kind, code, label in d.get('clips', []):
            self.make_video({'candidate_id': cand.id, 'kind': 'clip', 'state': 'published', 'clip_type': kind,
                             'clip_language_id': self.lang(code).id if code else False, 'clip_label': label,
                             'language_code': code or lang, 'duration': 15.0, 'published_date': self.ago(25)},
                            f"{d['key']}-clip")
        return video

    # -- applications ----------------------------------------------------
    def pool_for(self, job, size):
        """Best fits first: people who pass the job's own deck filters, then the same role or category."""
        from ..services import matching
        filters = matching.normalise_filters(job, {})
        scored = []
        for key, cand in self.cands.items():
            passes = matching.passes_filters(cand, job, filters)
            shared = bool(job.jabjob_role_id & cand.role_ids)
            same_cat = bool(job.category_id & cand.category_ids)
            tier = 0 if shared else (1 if same_cat else 2)
            scored.append((tier if passes else tier + 3, self.rng.random(), key))
        scored.sort()
        return [k for _a, _b, k in scored[:size]]

    def plan_statuses(self, job, n):
        """A believable spread of statuses for a job of this age."""
        age = (self.now - job.jabjob_published_date).days
        if job.jabjob_state == 'closed':
            base = ['hired', 'not_selected', 'not_selected', 'offer_declined', 'not_selected', 'withdrawn',
                    'not_selected', 'not_selected']
        elif age <= 2:
            base = ['sent', 'sent', 'sent', 'shortlisted', 'sent', 'not_selected', 'sent']
        elif age <= 6:
            base = ['answers_sent', 'answer_questions', 'shortlisted', 'sent', 'sent', 'not_selected',
                    'answers_sent', 'sent']
        else:
            base = ['round2', 'answers_sent', 'offer', 'not_selected', 'answer_questions', 'sent', 'withdrawn',
                    'shortlisted', 'hired', 'round2']
        base = base[:n]
        return sorted(base, key=lambda st: st != 'sent')  # the best fits are still waiting in the deck

    def make_applications(self):
        for key, job in self.jobs.items():
            n = self.rng.randint(5, 8) if job.jabjob_state == 'published' else 6
            for cand_key, status in zip(self.pool_for(job, n), self.plan_statuses(job, n)):
                self.apply(job, self.cands[cand_key], status, lang=self.cand_data[cand_key]['lang'],
                           answer_media=f'{cand_key}-answer')

    def apply(self, job, cand, status, lang='en', answer_media='you-answer', owner=None):
        """Take one application to ``status`` through the app's own steps."""
        Cand = self.env['jabjob.candidate']
        app = Cand.create_application(cand, job)
        app.jabjob_demo = True
        owner = owner or job.employer_user_id
        steps = ['sent', 'shortlisted', 'answer_questions', 'answers_sent', 'round2', 'offer', 'hired']
        target = {'not_selected': self.rng.choice(['sent', 'shortlisted', 'answers_sent']),
                  'withdrawn': self.rng.choice(['sent', 'shortlisted']),
                  'offer_declined': 'offer'}.get(status, status)
        reached = steps.index(target)
        if reached >= 1:
            app.jabjob_shortlist()
            app.jabjob_rate(self.rng.choice([3, 4, 4, 5]))
            if self.rng.random() < 0.4:
                labels = self.env['jabjob.label'].search([('org_id', '=', job.employer_id.id)])
                if labels:
                    app.jabjob_label_ids = [(4, self.rng.choice(labels).id)]
        if reached >= 2:
            app.jabjob_send_questions()
        if reached >= 3:
            for q in job.question_ids:
                self.make_video({'candidate_id': cand.id, 'kind': 'reply', 'state': 'uploaded',
                                 'applicant_id': app.id, 'question_id': q.id, 'question_text': q.text,
                                 'language_code': lang, 'duration': 20.0}, answer_media)
            app.jabjob_submit_replies()
            self.env['jabjob.scorecard'].create({
                'applicant_id': app.id, 'user_id': owner.id, 'overall': self.rng.choice([3, 4, 5]),
                'communication': self.rng.choice([3, 4, 5]), 'skills': self.rng.choice([3, 4, 5]),
                'fit': self.rng.choice([3, 4, 5]), 'recommend': self.rng.choice(['yes', 'yes', 'maybe']),
                'note': 'Clear answers, good energy.' if lang == 'en' else 'ردود واضحة وطاقة حلوة.'})
        if reached >= 4:
            app.jabjob_invite_round2()
            self.book_slot(job, app, past=reached >= 5)
        if reached >= 5:
            app.jabjob_make_offer(pay=job.pay_max or job.pay_min, start_date=self.now.date() + timedelta(days=14),
                                  note='Welcome to the team! Bring your ID and two photos on day one.')
        if reached >= 6:
            app.jabjob_answer_offer(True, note='Thank you, see you soon!')
        if status == 'offer_declined':
            app.jabjob_answer_offer(False, note='I accepted another offer closer to home.')
        elif status == 'not_selected':
            app.jabjob_reject(self.rng.choice(REASONS))
        elif status == 'withdrawn':
            app.jabjob_withdraw()
        if reached >= 1 and status not in ('withdrawn',) and app.active and (reached >= 3 or self.rng.random() < 0.5):
            self.chat(app, owner, lang, cand, long=reached >= 4)
        self.timeline[app.id] = {'reached': reached, 'status': status}
        return app

    def book_slot(self, job, app, past=False):
        day = self.now.replace(hour=8, minute=0, second=0, microsecond=0)
        start = day + timedelta(days=-3 if past else self.rng.randint(1, 5), hours=self.rng.choice([0, 1, 2, 5]))
        video = self.rng.random() < 0.4
        slot = self.env['jabjob.slot'].create({
            'job_id': job.id, 'start': start, 'duration_minutes': 30, 'mode': 'video' if video else 'in_person',
            'location': False if video else (job.employer_id.jabjob_locations or 'Cairo'),
            'reminded_day': True, 'reminded_soon': True})
        if past:
            slot.book(app)
        else:
            app.jabjob_book_slot(slot)
        slot.write({'reminded_day': True, 'reminded_soon': True})
        # a free slot next to it, for the employer's calendar
        self.env['jabjob.slot'].create({'job_id': job.id, 'start': start + timedelta(hours=1),
                                        'mode': slot.mode, 'location': slot.location,
                                        'reminded_day': True, 'reminded_soon': True})

    def chat(self, app, owner, lang, cand, long=False):
        lines = C.CHAT_AR if lang == 'ar' else C.CHAT_EN
        first = (cand.name or '').split()[0]
        Msg = self.env['jabjob.message']
        for side, text in lines[:4 if long else 2]:
            Msg.create({'applicant_id': app.id, 'side': side, 'body': text.format(first=first),
                        'author_id': (owner if side == 'employer' else cand.user_id).id,
                        'read': side == 'employer' or self.rng.random() < 0.6})

    # -- candidate extras ------------------------------------------------
    def make_candidate_extras(self):
        jobs = [j for j in self.jobs.values() if j.jabjob_state == 'published']
        orgs = list(self.orgs.values())
        for key, cand in self.cands.items():
            for job in self.rng.sample(jobs, 2):
                self.env['jabjob.saved.job'].create({'candidate_id': cand.id, 'job_id': job.id})
            for org in self.rng.sample(orgs, 2):
                self.env['jabjob.follow'].create({'candidate_id': cand.id, 'org_id': org.id})
            if cand.applicant_ids.filtered(lambda a: a.jabjob_status == 'hired'):
                app = cand.applicant_ids.filtered(lambda a: a.jabjob_status == 'hired')[:1]
                stars, comment = self.rng.choice(C.REVIEWS)
                self.env['jabjob.employer.review'].create({'applicant_id': app.id, 'org_id': app.job_id.employer_id.id,
                                                           'stars': stars, 'comment': comment})
        # a few more reviews so company pages show ratings
        done = self.env['hr.applicant'].search([('jabjob_demo', '=', True), ('answers_date', '!=', False),
                                                ('active', '=', False)], limit=8)
        for app in done:
            if not self.env['jabjob.employer.review'].search_count([('applicant_id', '=', app.id)]):
                stars, comment = self.rng.choice(C.REVIEWS)
                self.env['jabjob.employer.review'].create({'applicant_id': app.id, 'org_id': app.job_id.employer_id.id,
                                                           'stars': max(3, stars - 1), 'comment': comment})

    # -- the person loading the demo -------------------------------------
    def make_for_user(self, phone):
        login = normalise_phone(phone)
        user = self.env['res.users'].search([('login', '=', login)], limit=1)
        if not user:
            self.summary['your_account'] = f'No account with phone {login}: sign up in the app first.'
            return
        partner = user.partner_id
        done = []
        org = partner.commercial_partner_id if partner.parent_id else None
        if org and not org.jabjob_demo:
            jobs = self.make_jobs([dict(j, company=None) for j in C.OWN_JOBS], org=org, owner=user)
            for job in jobs:
                statuses = self.plan_statuses(job, 7)
                for cand_key, status in zip(self.pool_for(job, 7), statuses):
                    self.apply(job, self.cands[cand_key], status, lang=self.cand_data[cand_key]['lang'],
                               answer_media=f'{cand_key}-answer', owner=user)
            done.append(f'{len(jobs)} demo jobs with applicants in {org.name}')
        cand = self.env['jabjob.candidate'].search([('user_id', '=', user.id)], limit=1)
        if cand:
            picks = [('hz_english', 'sent'), ('bb_barista', 'shortlisted'), ('nc_reception', 'answer_questions'),
                     ('pg_sales', 'answers_sent'), ('nc_guestrel', 'round2'), ('mf_social', 'offer'),
                     ('nc_night', 'not_selected')]
            for job_key, status in picks:
                job = self.jobs[job_key]
                self.apply(job, cand, status)
            for job_key in ('sq_visual', 'ns_admissions', 'hz_french'):
                self.env['jabjob.saved.job'].create({'candidate_id': cand.id, 'job_id': self.jobs[job_key].id})
            for org_key in ('nilecrest', 'beanbar', 'horizon'):
                if not self.env['jabjob.follow'].search_count([('candidate_id', '=', cand.id),
                                                               ('org_id', '=', self.orgs[org_key].id)]):
                    self.env['jabjob.follow'].create({'candidate_id': cand.id, 'org_id': self.orgs[org_key].id})
            done.append(f'{len(picks)} demo applications on your candidate side')
        self.summary['your_account'] = '; '.join(done) or 'Your account has no company and no candidate profile yet.'

    # -- dates -------------------------------------------------------------
    def spread_dates(self):
        """The steps above all happened "now": move them back to believable days."""
        cr = self.env.cr
        self.env.flush_all()
        apps = self.env['hr.applicant'].with_context(active_test=False).search([('jabjob_demo', '=', True)])
        for app in apps:
            job = app.job_id
            start = job.jabjob_published_date or self.ago(10)
            span = max(self.now - start, timedelta(hours=6))
            t = start + span * self.rng.uniform(0.05, 0.35)
            gap = span * 0.12
            dates = {'create_date': t}

            def step(field, cond):
                nonlocal t
                if cond:
                    t = min(t + gap * self.rng.uniform(0.6, 1.4), self.now - timedelta(minutes=30))
                    dates[field] = t

            step('viewed_date', app.swipe or self.rng.random() < 0.6)
            step('swipe_date', bool(app.swipe_date))
            step('questions_sent_date', bool(app.questions_sent_date))
            step('answers_date', bool(app.answers_date))
            step('round2_invited_date', bool(app.round2_invited_date))
            step('offer_date', bool(app.offer_date))
            step('offer_answer_date', bool(app.offer_answer_date))
            step('hired_date', bool(app.hired_date))
            step('refuse_date', bool(app.refuse_date))
            step('withdrawn_date', bool(app.withdrawn_date))
            if 'questions_sent_date' in dates:
                deadline = dates['questions_sent_date'] + timedelta(hours=72)
                dates['questions_deadline'] = max(deadline, self.now + timedelta(hours=20)) \
                    if not app.answers_date else deadline
            sets = ', '.join(f'{k} = %s' for k in dates)
            cr.execute(f'UPDATE hr_applicant SET {sets}, write_date = %s WHERE id = %s',
                       [*dates.values(), t, app.id])
            last = t
            cr.execute('UPDATE jabjob_video SET create_date = %s, sent_date = CASE WHEN sent_date IS NULL '
                       'THEN NULL ELSE %s END WHERE applicant_id = %s',
                       [dates.get('answers_date', last), dates.get('answers_date', last), app.id])
            # chat messages after the shortlist, a few hours apart
            cr.execute('SELECT id FROM jabjob_message WHERE applicant_id = %s ORDER BY id', [app.id])
            base = dates.get('swipe_date', last)
            for i, (msg_id,) in enumerate(cr.fetchall()):
                when = min(base + timedelta(hours=3 + 5 * i), self.now - timedelta(minutes=10))
                cr.execute('UPDATE jabjob_message SET create_date = %s WHERE id = %s', [when, msg_id])
            # the bell: each notification at the time of its step
            by_kind = {'new_applicant': dates['create_date'], 'shortlisted': dates.get('swipe_date'),
                       'questions': dates.get('questions_sent_date'), 'answers_in': dates.get('answers_date'),
                       'round2': dates.get('round2_invited_date'), 'round2_booked': dates.get('round2_invited_date'),
                       'slot_booked': dates.get('round2_invited_date'), 'offer': dates.get('offer_date'),
                       'offer_accepted': dates.get('hired_date'), 'hired': dates.get('hired_date'),
                       'offer_declined': dates.get('offer_answer_date'), 'not_selected': dates.get('refuse_date'),
                       'withdrawn': dates.get('withdrawn_date')}
            for kind, when in by_kind.items():
                if when:
                    cr.execute('UPDATE jabjob_inbox SET create_date = %s WHERE applicant_id = %s AND kind = %s',
                               [when, app.id, kind])
                    cr.execute('UPDATE jabjob_notification SET create_date = %s, sent_at = %s '
                               'WHERE applicant_id = %s AND kind = %s', [when, when, app.id, kind])
        # older bell items are read, the last day's are not
        cr.execute("UPDATE jabjob_inbox SET read = TRUE WHERE create_date < %s AND applicant_id IN %s",
                   [self.now - timedelta(days=1), tuple(apps.ids) or (0,)])
        cr.execute('UPDATE hr_job SET create_date = jabjob_published_date - interval \'2 hours\' '
                   'WHERE jabjob_demo AND jabjob_published_date IS NOT NULL')
        self.env.invalidate_all()
