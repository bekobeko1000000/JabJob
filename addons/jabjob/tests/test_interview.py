"""Live video interviews: room per applicant, join link without an account, recording consent,
signalling, live transcript and notes, summary, the manager's interview pack and access rules."""
import base64
import json
import os
from unittest.mock import patch

from odoo.tests import HttpCase, TransactionCase, tagged

from .common import chat_job, future, make_candidate, make_employer


def _job(env, user, org):
    job, _ = chat_job(env, user, org, [
        'I need 2 receptionists in Dubai Marina, fluent English, full time, 9000 to 11000 AED a month'])
    job.action_jabjob_publish()
    return job


@tagged('post_install', '-at_install', 'jabjob')
class TestInterviewModel(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.emp_user, cls.org = make_employer(env, '+971500900001')
        cls.sara_user, cls.sara = make_candidate(env, '+971500900010', 'Sara')
        cls.job = _job(env, cls.emp_user, cls.org)
        _s, cls.app = env['jabjob.swipe'].do_swipe(cls.job, cls.sara, 'right', cls.emp_user)

    def test_video_slot_opens_jabjob_room(self):
        slot = self.env['jabjob.slot'].create({'job_id': self.job.id, 'start': future(30), 'mode': 'video'})
        self.app.jabjob_invite_round2()
        self.app.jabjob_book_slot(slot)
        itv = self.env['jabjob.interview'].search([('applicant_id', '=', self.app.id)])
        self.assertEqual(len(itv), 1)
        self.assertEqual(itv.slot_id, slot)
        self.assertTrue(slot.meeting_url.endswith('/i/' + itv.token))
        msg = self.env['jabjob.notification'].search([('kind', '=', 'round2_booked'), ('applicant_id', '=', self.app.id)])
        self.assertIn('/i/' + itv.token, msg.body)
        # same room when asked again; cancelled when the candidate asks for another time
        self.assertEqual(self.env['jabjob.interview'].for_applicant(self.app), itv)
        slot.jabjob_ask_another_time(self.app)
        self.assertEqual(itv.state, 'cancelled')

    def test_rule_questions_live_notes_and_summary(self):
        itv = self.env['jabjob.interview'].for_applicant(self.app, host=self.emp_user)
        qs = itv.generate_questions(lang='en')
        self.assertTrue(4 <= len(qs) <= 8)
        self.assertEqual(itv.questions_source, 'rules')
        self.assertTrue(all(q['source'] == 'ai' and q['id'] for q in qs))
        # own question kept when regenerating
        qs.append({'text': 'Can you work night shifts?', 'source': 'own', 'area': 'fit'})
        itv.set_questions(qs)
        again = itv.generate_questions(lang='en')
        self.assertIn('Can you work night shifts?', [q['text'] for q in again])
        itv.start(self.emp_user)
        self.assertEqual(itv.state, 'live')
        itv.add_transcript('interviewer', 5, 'Tell me about your last job.')
        itv.add_transcript('candidate', 9, 'I worked 3 years at the Marina Hotel front desk. I checked in 80 guests a day.')
        live = itv.refresh_live(force=True)
        self.assertEqual(live['source'], 'rules')
        self.assertTrue(any('80 guests' in n for n in live['notes']))
        marked = itv.questions()
        marked[0].update(asked=True, rating=4, note='Clear example')
        itv.set_questions(marked)
        itv.end()
        self.assertEqual(itv.state, 'ended')
        report = itv.make_report()
        self.assertEqual(report['source'], 'rules')
        self.assertIn('1 of', report['summary'])
        self.assertEqual([c['key'] for c in report['criteria']], ['communication', 'skills', 'experience', 'fit'])

    def test_unknown_signal_and_guest_api_has_no_ai(self):
        itv = self.env['jabjob.interview'].for_applicant(self.app)
        with self.assertRaises(Exception):
            itv.post_signal('guest', 'evil', '{}')
        itv.notes = 'secret team note'
        guest = itv.to_api_guest()
        self.assertNotIn('notes', guest)
        self.assertNotIn('questions', guest)
        self.assertEqual(guest['name'], 'Sara')

    def test_ice_servers(self):
        from ..models.interview import ice_servers
        with patch.dict(os.environ, {'JABJOB_TURN_URLS': 'turn:turn.example.com:3478', 'JABJOB_TURN_SECRET': 's3cret',
                                     'JABJOB_TURN_CF_KEY_ID': '', 'JABJOB_TURN_CF_KEY_TOKEN': ''}):
            servers = ice_servers(self.env, 'jj1h')
        self.assertEqual(servers[-1]['urls'], ['turn:turn.example.com:3478'])
        self.assertTrue(servers[-1]['username'].endswith(':jj1h'))
        self.assertTrue(servers[-1]['credential'])


@tagged('post_install', '-at_install', 'jabjob')
class TestInterviewApi(HttpCase):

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

    def test_full_interview(self):
        emp_user, org = make_employer(self.env, '+971500910001')
        _u, sara = make_candidate(self.env, '+971500910010', 'Sara')
        job = _job(self.env, emp_user, org)
        _s, app = self.env['jabjob.swipe'].do_swipe(job, sara, 'right', emp_user)
        manager, _org2 = make_employer(self.env, '+971500910002', name='Mona Manager', company='Temp Co')
        manager.partner_id.write({'parent_id': org.id, 'jabjob_team_role': 'viewer'})
        self.assertEqual(manager.partner_id.commercial_partner_id, org)

        self.login('+971500910001')
        status, out = self.call(f'/employer/applicants/{app.id}/interview', {'send': True})
        self.assertEqual(status, 200, out)
        itv = out['interview']
        token = itv['join_url'].rsplit('/', 1)[1]
        link = self.env['jabjob.notification'].search([('kind', '=', 'interview_link')])
        self.assertIn(token, link.body)
        status, out = self.call(f'/employer/interviews/{itv["id"]}/questions/generate', {'lang': 'en'})
        self.assertEqual(status, 200, out)
        self.assertTrue(out['questions'])
        status, out = self.call(f'/employer/interviews/{itv["id"]}/start', {})
        self.assertEqual(out['interview']['state'], 'live')
        self.call(f'/employer/interviews/{itv["id"]}/signals', {'kind': 'offer', 'payload': '{"sdp":"x"}'})

        # the candidate: no account
        self.call('/auth/logout', {})
        status, out = self.call(f'/public/interview/{token}')
        self.assertEqual(status, 200)
        self.assertEqual(out['interview']['job'], job.name)
        self.assertNotIn('questions', out['interview'])
        status, _out = self.call(f'/public/interview/{token}/signals')
        self.assertEqual(status, 403)  # must agree to the recording first
        status, _out = self.call(f'/public/interview/{token}/ice')
        self.assertEqual(status, 410)
        status, out = self.call(f'/public/interview/{token}/join', {'agree': True})
        self.assertEqual(status, 200, out)
        status, out = self.call(f'/public/interview/{token}/signals?after=0')
        self.assertEqual([s['kind'] for s in out['signals']], ['offer'])
        status, out = self.call(f'/public/interview/{token}/ice')
        self.assertTrue(out['ice_servers'])
        self.call(f'/public/interview/{token}/signals', {'kind': 'answer', 'payload': '{"sdp":"y"}'})
        status, _out = self.call('/public/interview/wrong-token')
        self.assertEqual(status, 404)
        _status, out = self.call(f'/employer/interviews/{itv["id"]}')
        self.assertFalse(isinstance(out, dict) and 'interview' in out)  # signed out: login page

        # back to the interviewer: transcript, recording, summary, share
        self.login('+971500910001')
        status, out = self.call(f'/employer/interviews/{itv["id"]}/signals?after=0')
        self.assertEqual([s['kind'] for s in out['signals']], ['answer'])
        self.assertTrue(out['guest_online'])
        status, out = self.call(f'/employer/interviews/{itv["id"]}/speech',
                                {'who': 'candidate', 'at': 12, 'text': 'I speak English and Arabic, 4 years at a hotel.'})
        self.assertEqual(status, 200, out)
        self.assertEqual(out['rows'][0]['who'], 'candidate')
        # audio without a speech-to-text provider: nothing added, no error
        status, out = self.call(f'/employer/interviews/{itv["id"]}/speech',
                                {'who': 'candidate', 'at': 20, 'audio': base64.b64encode(b'abc').decode()})
        self.assertEqual((status, out['rows']), (200, []))
        status, out = self.call(f'/employer/interviews/{itv["id"]}/recording', {'mime': 'video/webm;codecs=vp8'})
        self.assertEqual(status, 200, out)
        res = self.url_open(out['upload']['url'], data=b'webm-bytes', headers={'X-JabJob': '1'})
        self.assertEqual(res.status_code, 200, res.text)
        status, out = self.call(f'/employer/interviews/{itv["id"]}/end', {})
        self.assertEqual(out['interview']['state'], 'ended')
        status, out = self.call(f'/employer/interviews/{itv["id"]}/recording/done', {'duration': 600})
        self.assertEqual(status, 200, out)
        self.assertTrue(out['interview']['recording'])
        video_id = out['interview']['recording']['id']
        status, out = self.call(f'/employer/interviews/{itv["id"]}/report', {'notes': 'Warm, clear English'})
        self.assertTrue(out['interview']['report']['summary'])
        status, out = self.call(f'/employer/interviews/{itv["id"]}/share',
                                {'member_ids': [manager.partner_id.id], 'emails': ['boss@example.com'], 'note': 'Please look'})
        self.assertEqual(status, 200, out)
        self.assertIn('Mona Manager', out['sent'])
        self.assertTrue(self.env['jabjob.inbox'].search([('user_id', '=', manager.id), ('kind', '=', 'interview_pack')]))
        status, bad = self.call(f'/employer/interviews/{itv["id"]}/share', {'emails': ['not-an-email']})
        self.assertEqual(status, 400)
        report_token = out['url'].rsplit('/', 1)[1]

        # the manager's link works without signing in; the recording plays only with it
        self.call('/auth/logout', {})
        status, out = self.call(f'/public/interview-report/{report_token}')
        self.assertEqual(status, 200, out)
        rep = out['report']
        self.assertEqual(rep['name'], app.partner_name)
        self.assertEqual(rep['notes'], 'Warm, clear English')
        self.assertTrue(rep['transcript'])
        self.assertIn('rt=', rep['recording']['play_url'])
        self.assertEqual(self.url_open(rep['recording']['play_url']).status_code, 200)
        self.assertEqual(self.url_open(f'/api/jabjob/videos/{video_id}/stream').status_code, 404)
        status, _out = self.call('/public/interview-report/nope')
        self.assertEqual(status, 404)
        # the candidate's link is closed after the call
        status, _out = self.call(f'/public/interview/{token}/join', {'agree': True})
        self.assertEqual(status, 410)

    def test_other_company_cannot_open_room(self):
        emp_user, org = make_employer(self.env, '+971500920001')
        _u, sara = make_candidate(self.env, '+971500920010', 'Sara')
        job = _job(self.env, emp_user, org)
        _s, app = self.env['jabjob.swipe'].do_swipe(job, sara, 'right', emp_user)
        itv = self.env['jabjob.interview'].for_applicant(app)
        make_employer(self.env, '+971500920002', company='Other Co')
        self.login('+971500920002')
        status, _out = self.call(f'/employer/interviews/{itv.id}')
        self.assertEqual(status, 404)
        status, _out = self.call(f'/employer/applicants/{app.id}/interview', {})
        self.assertEqual(status, 404)
