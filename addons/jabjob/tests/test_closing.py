"""Wuzzuf gaps: offer step, video-call links, ask for another time, question sets, Excel export,
Odoo connector, who viewed my Vesume, email sign-in/alerts/receipts, free candidate boost."""
import io
import json
import os
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import HttpCase, TransactionCase, tagged

from .common import chat_job, future, make_candidate, make_employer


def _job(env, user, org):
    job, _ = chat_job(env, user, org, [
        'I need 2 receptionists in Dubai Marina, fluent English, full time, 9000 to 11000 AED a month'])
    job.action_jabjob_publish()
    return job


@tagged('post_install', '-at_install', 'jabjob')
class TestClosingModels(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.emp_user, cls.org = make_employer(env, '+971500700001')
        cls.sara_user, cls.sara = make_candidate(env, '+971500700010', 'Sara')
        cls.job = _job(env, cls.emp_user, cls.org)
        _s, cls.app = env['jabjob.swipe'].do_swipe(cls.job, cls.sara, 'right', cls.emp_user)

    def test_offer_accept_hires(self):
        self.app.jabjob_make_offer(pay=10000, start_date='2027-01-10', place='Marina Hotel lobby', note='Welcome')
        self.assertEqual(self.app.jabjob_status, 'offer')
        msg = self.env['jabjob.notification'].search([('kind', '=', 'offer'), ('applicant_id', '=', self.app.id)])
        self.assertIn('10,000', msg.body)
        self.app.jabjob_answer_offer(True)
        self.assertEqual(self.app.jabjob_status, 'hired')
        self.assertEqual(self.app.offer_answer, 'accepted')
        keys = [s['key'] for s in self.app._jj_timeline()]
        self.assertIn('offer', keys)
        self.assertTrue(self.env['jabjob.inbox'].search([('kind', '=', 'offer_accepted')]))

    def test_offer_decline_closes(self):
        self.app.jabjob_make_offer(pay=0)
        self.app.jabjob_answer_offer(False, note='Took another job')
        self.assertEqual(self.app.jabjob_status, 'offer_declined')
        self.assertFalse(self.app.active)
        self.assertEqual(self.app._jj_timeline()[-1]['key'], 'offer_declined')
        with self.assertRaises(UserError):
            self.app.jabjob_answer_offer(True)

    def test_video_slot_gets_link_and_reschedule(self):
        slot = self.env['jabjob.slot'].create({'job_id': self.job.id, 'start': future(30), 'mode': 'video'})
        own = self.env['jabjob.slot'].create({'job_id': self.job.id, 'start': future(40), 'mode': 'video',
                                              'location': 'Zoom: https://zoom.us/j/123 pass 9'})
        self.app.jabjob_invite_round2()
        with patch.dict(os.environ, {'JABJOB_INTERVIEW_ROOMS': '0'}):
            self.app.jabjob_book_slot(slot)
        self.assertTrue(slot.meeting_url.startswith('https://meet.jit.si/JabJob-'))
        self.assertEqual(slot.event_id.videocall_location, slot.meeting_url)
        slot.jabjob_ask_another_time(self.app, note='Exam that day')
        self.assertFalse(slot.applicant_id)
        self.assertFalse(slot.meeting_url)
        self.assertEqual(self.app.jabjob_status, 'round2')
        self.assertTrue(self.env['jabjob.inbox'].search([('kind', '=', 'reschedule_asked')]))
        self.app.jabjob_book_slot(own)
        self.assertEqual(own.meeting_url, 'https://zoom.us/j/123')

    def test_question_set(self):
        Set = self.env['jabjob.question.set']
        qset = Set.save_for(self.org, 'Front desk', [{'text': 'Greet a guest in English'}, {'text': ' '},
                                                     {'text': 'Handle a complaint', 'max_seconds': 500}])
        self.assertEqual(len(qset.line_ids), 2)
        self.assertEqual(qset.line_ids[1].max_seconds, 180)
        qset.apply_to(self.job)
        self.assertEqual(self.job.question_ids.mapped('text'), ['Greet a guest in English', 'Handle a complaint'])
        with self.assertRaises(UserError):
            Set.save_for(self.org, 'Empty', [])

    def test_views_one_per_day(self):
        View = self.env['jabjob.vesume.view']
        View.log(self.org, self.sara, job=self.job)
        View.log(self.org, self.sara, job=self.job)
        rows = View.for_candidate(self.sara)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['name'], self.org.name)
        self.job.confidential = True
        self.assertIsNone(View.for_candidate(self.sara)[0]['name'])

    def test_odoo_push_on_hire(self):
        self.org.sudo().write({'jabjob_odoo_url': 'https://acme.odoo.com', 'jabjob_odoo_db': 'acme',
                               'jabjob_odoo_login': 'hr@acme.com', 'jabjob_odoo_key': 'k'})
        calls = []

        def fake(url, service, method, *args):
            calls.append((service, method, args))
            if method == 'login':
                return 7
            if method == 'execute_kw':
                return [] if args[4] == 'search' else 42
            return {}
        with patch.object(type(self.env['jabjob.odoo.connector']), '_rpc', side_effect=fake, autospec=False):
            self.app.jabjob_decide(True)
        self.assertEqual(self.app.odoo_employee_ref, '42')
        created = [c for c in calls if c[1] == 'execute_kw' and c[2][4] == 'create'][0]
        self.assertEqual(created[2][5][0][0]['name'], self.app.partner_name)

    def test_odoo_push_failure_is_reported(self):
        self.org.sudo().write({'jabjob_odoo_url': 'https://acme.odoo.com', 'jabjob_odoo_db': 'acme',
                               'jabjob_odoo_login': 'hr@acme.com', 'jabjob_odoo_key': 'bad'})
        with patch.object(type(self.env['jabjob.odoo.connector']), '_rpc', return_value=False):
            self.app.jabjob_decide(True)
        self.assertEqual(self.app.jabjob_status, 'hired')
        self.assertIn('did not accept', self.app.odoo_push_error)

    def test_email_alert_and_receipt(self):
        self.emp_user.partner_id.write({'email': 'hr@marina.test', 'jabjob_email_verified': True})
        with patch('odoo.addons.jabjob.services.email.send', return_value=True) as send:
            self.env['jabjob.inbox'].post_employer(self.org, 'withdrawn', values={'name': 'Sara', 'job': 'X'})
            self.assertEqual(send.call_args[0][1], 'hr@marina.test')
            plan = self.env.ref('jabjob.plan_basic')
            pay = self.env['jabjob.payment'].create({'employer_id': self.org.id, 'user_id': self.emp_user.id,
                                                     'plan_id': plan.id, 'months': 1, 'amount': 2800,
                                                     'currency': 'EGP', 'state': 'paid',
                                                     'paid_date': fields.Datetime.now()})
            self.assertEqual(pay.email_receipt(), 1)
            self.assertIn(pay.reference, send.call_args[0][2])

    def test_free_boost(self):
        Pay = self.env['jabjob.payment']
        self.assertTrue(Pay.boost_offer()['free'])
        Pay.activate_free_boost(self.sara, self.sara_user)
        self.assertTrue(self.sara.jabjob_is_featured())
        with self.assertRaises(UserError):
            Pay.activate_free_boost(self.sara, self.sara_user)
        with patch.dict(os.environ, {'JABJOB_CANDIDATES_FREE': '0', 'JABJOB_BOOST_PRICE': '99'}):
            self.assertEqual(Pay.boost_offer()['price'], 99.0)


@tagged('post_install', '-at_install', 'jabjob')
class TestClosingApi(HttpCase):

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
        return res.status_code, (res.json() if 'json' in res.headers.get('Content-Type', '') else res)

    def login(self, phone):
        _s, out = self.call('/auth/otp/request', {'phone': phone})
        status, out = self.call('/auth/otp/verify', {'phone': phone, 'code': out['debug_code']})
        self.assertEqual(status, 200, out)
        return out

    def test_employer_flow_export_and_email_login(self):
        emp_user, org = make_employer(self.env, '+971500800001')
        _u, sara = make_candidate(self.env, '+971500800010', 'Sara')
        job = _job(self.env, emp_user, org)
        _s, app = self.env['jabjob.swipe'].do_swipe(job, sara, 'right', emp_user)
        self.login('+971500800001')
        # offer
        status, out = self.call(f'/employer/applicants/{app.id}/offer',
                                {'pay': 9500, 'start_date': '2027-02-01', 'place': 'Lobby'})
        self.assertEqual(status, 200, out)
        self.assertEqual(out['applicant']['offer']['pay'], 9500)
        self.assertEqual(out['applicant']['status'], 'offer')
        # question set from the job, then applied
        status, out = self.call('/employer/question-sets', {'name': 'Desk', 'job_id': job.id})
        self.assertEqual(status, 200, out)
        status, sets = self.call('/employer/question-sets')
        self.assertEqual(sets['sets'][0]['name'], 'Desk')
        status, out = self.call(f"/employer/jobs/{job.id}/question-sets/{sets['sets'][0]['id']}/apply", {})
        self.assertEqual(status, 200, out)
        # export
        status, res = self.call(f'/employer/jobs/{job.id}/export?scope=shortlist')
        self.assertEqual(status, 200)
        import openpyxl
        book = openpyxl.load_workbook(io.BytesIO(res.content))
        rows = list(book.active.values)
        self.assertEqual(rows[0][0], 'Name')
        self.assertEqual(rows[1][0], 'Sara')
        self.assertEqual(rows[1][1], '+971500800010')  # offer stage: contact shared
        # odoo settings (owner) without reaching any server
        with patch.object(type(self.env['jabjob.odoo.connector']), 'test', return_value=(True, 'Connected')):
            status, out = self.call('/employer/odoo', {'url': 'https://acme.odoo.com', 'db': 'acme',
                                                       'login': 'hr@acme.com', 'key': 'abc'})
        self.assertEqual(status, 200, out)
        self.assertTrue(out['odoo']['has_key'])
        self.assertNotIn('key', out['odoo'])
        status, out = self.call('/employer/odoo', {'url': 'http://insecure.example'})
        self.assertEqual(status, 400)
        # confirm an email, then sign in with it
        status, out = self.call('/account/email', {'email': 'HR@Marina.test'})
        self.assertEqual(status, 200, out)
        status, out = self.call('/account/email/confirm', {'code': out['debug_code']})
        self.assertEqual(out, {'email': 'hr@marina.test', 'verified': True, 'alerts': True})
        self.call('/auth/logout', {})
        status, out = self.call('/auth/email/request', {'email': 'nobody@x.test'})
        self.assertEqual(out, {'sent': True})
        status, out = self.call('/auth/email/request', {'email': 'hr@marina.test'})
        status, me = self.call('/auth/email/verify', {'email': 'hr@marina.test', 'code': out['debug_code']})
        self.assertEqual(status, 200, me)
        self.assertEqual(me['user']['role'], 'employer')

    def test_candidate_offer_reschedule_viewers_boost(self):
        emp_user, org = make_employer(self.env, '+971500800101')
        _u, sara = make_candidate(self.env, '+971500800110', 'Sara')
        job = _job(self.env, emp_user, org)
        _s, app = self.env['jabjob.swipe'].do_swipe(job, sara, 'right', emp_user)
        self.env['jabjob.vesume.view'].log(org, sara, job=job)
        slot = self.env['jabjob.slot'].create({'job_id': job.id, 'start': future(30), 'mode': 'video'})
        app.jabjob_invite_round2()
        app.jabjob_book_slot(slot)
        self.login('+971500800110')
        status, out = self.call('/candidate/viewers')
        self.assertEqual(out['viewers'][0]['name'], org.name)
        status, out = self.call(f'/candidate/applications/{app.id}')
        self.assertTrue(out['application']['booked_slot']['meeting_url'])
        status, out = self.call(f'/candidate/applications/{app.id}/reschedule', {'note': 'Sorry'})
        self.assertEqual(status, 200, out)
        self.assertIsNone(out['application']['booked_slot'])
        app.jabjob_make_offer(pay=9000)
        status, out = self.call(f'/candidate/applications/{app.id}/offer', {'accept': True})
        self.assertEqual(out['application']['status'], 'hired')
        status, out = self.call('/candidate/boost/free', {})
        self.assertEqual(status, 200, out)
        status, out = self.call('/candidate/boost')
        self.assertTrue(out['offer']['free'])
        self.assertTrue(out['featured_until'])
