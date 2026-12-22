"""Wuzzuf-level data and tools, video first: richer profile, clips, pre-fill, job card,
filters, scorecards, labels, withdraw, reasons, follow, verification."""
import json
import os
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import HttpCase, TransactionCase, tagged

from ..services import ai
from .common import chat_job, make_candidate, make_employer


def _job(env, user, org):
    job, _ = chat_job(env, user, org, [
        'I need 2 receptionists in Dubai Marina, fluent English, full time, 9000 to 11000 AED a month'])
    return job


@tagged('post_install', '-at_install', 'jabjob')
class TestRicherModels(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.emp_user, cls.org = make_employer(env, '+971500300001')
        cls.sara_user, cls.sara = make_candidate(env, '+971500300010', 'Sara')
        cls.lina_user, cls.lina = make_candidate(env, '+971500300012', 'Lina')

    def test_categories_loaded_and_roles_linked(self):
        self.assertGreaterEqual(self.env['jabjob.category'].search_count([]), 20)
        self.assertEqual(self.env.ref('jabjob.role_barista').category_id, self.env.ref('jabjob.cat_food_beverage'))
        ar = self.env.ref('jabjob.cat_hospitality').with_context(lang='ar_001').name
        self.assertNotEqual(ar, 'Hospitality / Hotels')

    def test_rule_prefill(self):
        text = ('Hi, I am Sara. I worked as a receptionist at Hilton for 4 years. I speak fluent English and '
                'Arabic, and I graduated from Cairo University.')
        out = ai._rule_profile(self.env, text)
        self.assertEqual(out['years_experience'], 4)
        self.assertEqual(out['career_level'], 'experienced')
        self.assertEqual(out['education_level'], 'bachelor')
        self.assertEqual({l['code'] for l in out['languages']}, {'en', 'ar'})
        self.assertIn('Front desk receptionist', out['job_titles'])
        self.assertEqual(out['experiences'][0]['company'], 'Hilton')

    def test_talent_filters(self):
        from ..models.talent import talent_filter_domain
        self.sara.write({'career_level': 'experienced', 'years_experience': 5, 'education_level': 'master',
                         'driving_licence': True, 'birth_year': fields.Date.today().year - 28})
        self.lina.write({'career_level': 'entry', 'years_experience': 1, 'education_level': 'secondary'})
        Cand = self.env['jabjob.candidate']
        found = Cand.search(talent_filter_domain({'education_level': 'bachelor', 'years_min': 3, 'licence': 1,
                                                  'age_max': 30}))
        self.assertIn(self.sara, found)
        self.assertNotIn(self.lina, found)
        total, pool = self.env['jabjob.talent.mark'].search_pool(self.org, filters={'career_level': 'entry'})
        self.assertIn(self.lina, pool)
        self.assertNotIn(self.sara, pool)
        # 'lang' is accepted as well as 'lang_code' (deck and applicant filters send it)
        self.assertEqual(talent_filter_domain({'lang': 'en', 'lang_level': 'fluent'}),
                         talent_filter_domain({'lang_code': 'en', 'lang_level': 'fluent'}))
        job = _job(self.env, self.emp_user, self.org)
        _total, rows = self.env['jabjob.swipe'].deck(job, filters={'extra': {'career_level': 'experienced'}})
        self.assertNotIn(self.lina, [r[0] for r in rows])
        self.lina.job_status = 'not_looking'
        _t, pool = self.env['jabjob.talent.mark'].search_pool(self.org)
        self.assertNotIn(self.lina, pool)

    def test_withdraw_reason_and_scorecards(self):
        job = _job(self.env, self.emp_user, self.org)
        job.action_jabjob_publish()
        app = self.env['jabjob.candidate'].create_application(self.sara, job)
        app.jabjob_withdraw()
        self.assertEqual(app.jabjob_status, 'withdrawn')
        self.assertTrue(self.env['jabjob.inbox'].search([('user_id', '=', self.emp_user.id), ('kind', '=', 'withdrawn')]))
        with self.assertRaises(UserError):
            app.jabjob_withdraw()
        app2 = self.env['jabjob.candidate'].create_application(self.lina, job)
        app2.jabjob_reject(reason='language')
        self.assertEqual(app2.jabjob_status, 'not_selected')
        self.assertEqual(app2.to_api_candidate()['not_selected_reason'], 'language')
        Card = self.env['jabjob.scorecard']
        Card.create({'applicant_id': app2.id, 'user_id': self.emp_user.id, 'overall': 4, 'recommend': 'yes'})
        Card.create({'applicant_id': app2.id, 'user_id': self.env.ref('base.user_admin').id, 'overall': 2})
        self.assertEqual(Card.summary(app2.scorecard_ids)['average'], 3.0)

    def test_follow_notifies_on_new_job(self):
        self.env['jabjob.follow'].create({'candidate_id': self.sara.id, 'org_id': self.org.id})
        job = _job(self.env, self.emp_user, self.org)
        job.action_jabjob_publish()
        self.assertTrue(self.env['jabjob.inbox'].search([('user_id', '=', self.sara_user.id),
                                                         ('kind', '=', 'followed_job')]))

    def test_verification_gate(self):
        job = _job(self.env, self.emp_user, self.org)
        with patch.dict(os.environ, {'JABJOB_VERIFY_EMPLOYERS': '1'}):
            job.action_jabjob_publish()
            self.assertEqual(job.jabjob_state, 'pending', 'ready, but not live before the company is checked')
            self.org.jabjob_verify_state = 'pending'
            self.org.action_jabjob_verify()
            self.assertEqual(job.jabjob_state, 'published')
            self.assertTrue(self.org.jabjob_verified)

    def test_close_expired_and_job_card(self):
        job = _job(self.env, self.emp_user, self.org)
        job.write({'category_id': self.env.ref('jabjob.cat_hospitality').id, 'workplace': 'hybrid',
                   'benefits': 'Medical insurance\nTransport', 'confidential': True,
                   'close_date': fields.Date.add(fields.Date.today(), days=-1)})
        job.action_jabjob_publish()
        data = job.to_api()
        self.assertEqual(data['benefits'], ['Medical insurance', 'Transport'])
        self.assertEqual(data['category']['name'], 'Hospitality / Hotels')
        self.env['hr.job']._cron_close_expired()
        self.assertEqual(job.jabjob_state, 'closed')

    def test_publish_with_category_only(self):
        job = self.env['hr.job'].create({'name': 'Accountant', 'is_jabjob': True, 'employer_id': self.org.id,
                                         'category_id': self.env.ref('jabjob.cat_accounting').id})
        self.env['jabjob.job.question'].create({'job_id': job.id, 'text': 'Tell us about month-end closing.'})
        job.action_jabjob_publish()
        self.assertEqual(job.jabjob_state, 'published')


@tagged('post_install', '-at_install', 'jabjob')
class TestRicherApi(HttpCase):

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param('jabjob.otp_debug', 'True')
        env_patch = patch.dict(os.environ, {'JABJOB_STORAGE': 'local'})
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def call(self, path, data=None, method=None):
        method = method or ('POST' if data is not None else 'GET')
        headers = {'Content-Type': 'application/json', 'X-JabJob': '1'}
        res = self.url_open('/api/jabjob' + path, data=json.dumps(data) if data is not None else None,
                            headers=headers, method=method)
        return res.status_code, res.json()

    def login(self, phone, **signup):
        _s, out = self.call('/auth/otp/request', {'phone': phone})
        status, out = self.call('/auth/otp/verify', {'phone': phone, 'code': out['debug_code'], **signup})
        self.assertEqual(status, 200, out)
        return out

    def test_candidate_profile_clip_prefill_and_jobs(self):
        emp_user, org = make_employer(self.env, '+971500400001')
        job = _job(self.env, emp_user, org)
        job.write({'workplace': 'remote', 'category_id': self.env.ref('jabjob.cat_hospitality').id})
        job.action_jabjob_publish()
        _u, sara = make_candidate(self.env, '+971500400010', 'Sara')
        self.login('+971500400010')
        hosp = self.env.ref('jabjob.cat_hospitality').id
        status, prof = self.call('/candidate/profile', {
            'career_level': 'experienced', 'years_experience': 4, 'job_titles': ['Receptionist', 'Guest relations'],
            'category_ids': [hosp], 'workplace': 'hybrid', 'job_status': 'open', 'hide_pay': True,
            'education_level': 'bachelor', 'birth_year': 1998, 'driving_licence': True,
            'experiences': [{'title': 'Receptionist', 'company': 'Hilton', 'date_start': '2021-03', 'is_current': True}],
            'educations': [{'level': 'bachelor', 'school': 'Cairo University', 'field': 'Tourism', 'year': 2020}],
        }, method='PUT')
        self.assertEqual(status, 200, prof)
        self.assertEqual(prof['job_titles'], ['Receptionist', 'Guest relations'])
        self.assertEqual(prof['experiences'][0]['company'], 'Hilton')
        self.assertEqual(prof['experiences'][0]['date_start'], '2021-03-01')
        self.assertEqual(prof['educations'][0]['school'], 'Cairo University')
        self.assertEqual(sara.experience, '3plus')
        exp_id = prof['experiences'][0]['id']
        # edit keeps the line, a missing one is removed
        status, prof = self.call('/candidate/profile', {'experiences': [
            {'id': exp_id, 'title': 'Senior receptionist', 'company': 'Hilton', 'is_current': True}]}, method='PUT')
        self.assertEqual(prof['experiences'][0]['id'], exp_id)

        # language proof clip
        fr = self.env.ref('jabjob.lang_fr') if self.env.ref('jabjob.lang_fr', raise_if_not_found=False) \
            else self.env.ref('jabjob.lang_en')
        status, out = self.call('/candidate/videos', {'kind': 'clip', 'clip_type': 'language', 'language_id': fr.id})
        self.assertEqual(status, 200, out)
        vid = self.env['jabjob.video'].browse(out['video']['id'])
        vid.store_local(b'fake', 'video/webm')
        status, out = self.call(f'/candidate/videos/{vid.id}/complete', {'duration': 20})
        self.assertEqual(status, 200, out)
        status, out = self.call(f'/candidate/videos/{vid.id}/publish', {'experience_id': exp_id})
        self.assertEqual(status, 200, out)
        _s, prof = self.call('/candidate/profile')
        self.assertEqual(len(prof['clips']), 1)
        self.assertEqual(prof['experiences'][0]['video']['id'], vid.id)
        status, out = self.call(f'/candidate/videos/{vid.id}/complete', {'duration': 50})
        self.assertEqual(status, 400)

        # pre-fill from the Vesume (rules: no API key in tests)
        status, out = self.call('/candidate/prefill')
        self.assertEqual(status, 200, out)
        self.assertIn('suggestions', out)

        # job search filters and labels
        status, out = self.call('/public/jobs?workplace=remote&quick=few')
        self.assertEqual(status, 200, out)
        self.assertEqual([j['id'] for j in out['jobs']], [job.id])
        self.assertEqual(out['jobs'][0]['label'], 'first')
        status, out = self.call(f'/public/jobs?category_id={hosp}&workplace=onsite')
        self.assertEqual(out['jobs'], [])

        # follow the company
        status, out = self.call(f'/candidate/follow/{org.id}', {'follow': True})
        self.assertEqual(status, 200, out)
        _s, out = self.call('/candidate/following')
        self.assertEqual(out['companies'][0]['id'], org.id)

        # apply, then withdraw
        status, out = self.call('/candidate/apply', {'share_token': job.share_token})
        self.assertEqual(status, 200, out)
        app_id = out['application']['id']
        status, out = self.call(f'/candidate/applications/{app_id}/withdraw', {})
        self.assertEqual(status, 200, out)
        self.assertEqual(out['application']['status'], 'withdrawn')

        # the employer sees hidden pay, the profile data, and can filter
        self.login('+971500400001')
        status, out = self.call(f'/employer/jobs/{job.id}/applicants?education_level=bachelor')
        self.assertEqual(status, 200, out)
        card = out['applicants'][0]['candidate']
        self.assertIsNone(card['pay'])
        self.assertEqual(card['experiences'][0]['title'], 'Senior receptionist')
        _s, out = self.call(f'/employer/jobs/{job.id}/applicants?education_level=master')
        self.assertEqual(out['applicants'], [])

    def test_employer_job_card_scorecards_labels_verification(self):
        emp_user, org = make_employer(self.env, '+971500500001')
        _u, sara = make_candidate(self.env, '+971500500010', 'Sara')
        job = _job(self.env, emp_user, org)
        self.login('+971500500001')
        status, out = self.call(f'/employer/jobs/{job.id}', {
            'title': 'Front desk agent', 'category_id': self.env.ref('jabjob.cat_hospitality').id,
            'career_level': 'entry', 'education_level': 'secondary', 'workplace': 'onsite',
            'benefits': ['Medical insurance', 'Meals'], 'confidential': True, 'close_date': '2099-01-31',
            'years_min': 1, 'years_max': 3}, method='PUT')
        self.assertEqual(status, 200, out)
        self.assertEqual(out['job']['benefits'], ['Medical insurance', 'Meals'])
        with patch.dict(os.environ, {'JABJOB_VERIFY_EMPLOYERS': '1'}):
            status, out = self.call(f'/employer/jobs/{job.id}/publish', {})
            self.assertEqual((status, out['job']['state'], out['job']['company_check']), (200, 'pending', 'missing'))
            status, out = self.call('/employer/verification', {'cr_number': '123456'})
            self.assertEqual(status, 200, out)
            self.assertEqual(out['verification']['state'], 'pending')
            status, out = self.call(f'/employer/jobs/{job.id}/publish', {})
            self.assertEqual(out['job']['state'], 'pending')
            org.action_jabjob_verify()
        self.assertEqual(job.jabjob_state, 'published')
        status, out = self.call(f'/public/jobs/{job.share_token}')
        self.assertIsNone(out['job']['employer'])

        app = self.env['jabjob.candidate'].create_application(sara, job)
        status, out = self.call(f'/employer/applicants/{app.id}/scorecard', {'overall': 5, 'recommend': 'yes',
                                                                            'note': 'Great English'})
        self.assertEqual(status, 200, out)
        self.assertEqual(out['applicant']['score_summary']['average'], 5.0)
        status, out = self.call('/employer/labels', {'name': 'Night shift'})
        label_id = out['label']['id']
        status, out = self.call(f'/employer/applicants/{app.id}/labels', {'label_ids': [label_id]})
        self.assertEqual(out['applicant']['labels'][0]['name'], 'Night shift')
        _s, out = self.call(f'/employer/jobs/{job.id}/applicants?label_id={label_id}')
        self.assertEqual(len(out['applicants']), 1)
        status, out = self.call(f'/employer/applicants/{app.id}/decide', {'hired': False, 'reason': 'position_filled'})
        self.assertEqual(status, 200, out)
        self.assertEqual(app.not_selected_reason, 'position_filled')
        status, out = self.call(f'/employer/jobs/{job.id}/duplicate', {})
        self.assertEqual(status, 200, out)
        self.assertEqual(out['job']['state'], 'draft')
        self.assertEqual(len(out['job']['questions']), len(job.question_ids))
