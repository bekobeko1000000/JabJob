import json
import os
from unittest.mock import patch

from odoo.tests import HttpCase, tagged

from .common import make_candidate, make_employer


@tagged('post_install', '-at_install', 'jabjob')
class TestApi(HttpCase):

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param('jabjob.otp_debug', 'True')
        # This test uploads through Odoo, so use local storage even when the
        # container is configured for S3 (S3 is covered by scripts/smoke.py).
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
        status, out = self.call('/auth/otp/request', {'phone': phone})
        self.assertEqual(status, 200, out)
        code = out['debug_code']
        status, out = self.call('/auth/otp/verify', {'phone': phone, 'code': code, **signup})
        self.assertEqual(status, 200, out)
        if out.get('needs_signup'):
            status, out = self.call('/auth/otp/verify', {'phone': phone, 'code': code, **signup})
        return out

    def test_signup_and_flow(self):
        # new candidate: first verify asks for details
        status, out = self.call('/auth/otp/request', {'phone': '+971501112222'})
        code = out['debug_code']
        status, out = self.call('/auth/otp/verify', {'phone': '+971501112222', 'code': '999999' if code != '999999' else '111111'})
        self.assertEqual(status, 401)
        status, out = self.call('/auth/otp/verify', {'phone': '+971501112222', 'code': code})
        self.assertTrue(out.get('needs_signup'))
        status, out = self.call('/auth/otp/verify', {'phone': '+971501112222', 'code': code,
                                                    'role': 'candidate', 'name': 'Nour', 'consent': True})
        self.assertEqual(status, 200, out)
        self.assertEqual(out['user']['role'], 'candidate')

        status, cat = self.call('/catalog')
        role_id = next(r['id'] for r in cat['roles'] if r['name'] == 'Front desk receptionist')
        en = next(l['id'] for l in cat['languages'] if l['code'] == 'en')
        marina = next(a['id'] for a in cat['areas'] if a['name'].startswith('Dubai Marina'))
        status, prof = self.call('/candidate/profile', {
            'role_ids': [role_id], 'area_id': marina, 'availability': 'full_time',
            'languages': [{'language_id': en, 'level': 'fluent'}]}, method='PUT')
        self.assertEqual(status, 200, prof)
        status, out = self.call('/candidate/videos', {'kind': 'vesume', 'role_id': role_id,
                                                     'script': 'Hello I am Nour and I love the front desk.'})
        self.assertEqual(status, 200, out)
        vid = out['video']['id']
        self.assertEqual(out['upload']['method'], 'POST')
        res = self.url_open(out['upload']['url'], data=b'webm-bytes',
                            headers={'Content-Type': 'video/webm', 'X-JabJob': '1'})
        self.assertEqual(res.status_code, 200, res.text)
        status, out = self.call(f'/candidate/videos/{vid}/complete', {'duration': 35})
        self.assertEqual(out['video']['state'], 'uploaded')
        self.assertTrue(out['video']['captions_vtt'])
        status, out = self.call(f'/candidate/videos/{vid}/publish', {})
        self.assertEqual(out['video']['state'], 'published', out)
        res = self.url_open(f'/api/jabjob/videos/{vid}/stream')
        self.assertEqual(res.content, b'webm-bytes')

        # employer
        self.call('/auth/logout', {})
        self.login('+971502223333', role='employer', name='Rana', company_name='Marina Hotel')
        status, out = self.call('/employer/jobs/chat', {'message': 'I need 2 receptionists in Dubai Marina, fluent English'})
        self.assertEqual(status, 200, out)
        job_id = out['job']['id']
        status, out = self.call('/employer/jobs/chat', {'job_id': job_id, 'message': 'Full time, 9000 to 11000 AED per month'})
        self.assertEqual(out['job']['pay']['max'], 11000)
        status, out = self.call(f'/employer/jobs/{job_id}/publish', {})
        self.assertEqual(out['job']['state'], 'published', out)
        status, deck = self.call(f'/employer/jobs/{job_id}/deck', {})
        self.assertEqual(status, 200, deck)
        nour = next(c for c in deck['cards'] if c['name'] == 'Nour')
        self.assertNotIn('phone', json.dumps(nour), 'no contact details on swipe cards')
        status, out = self.call(f'/employer/jobs/{job_id}/swipe', {'candidate_id': nour['id'], 'direction': 'right'})
        self.assertEqual(status, 200, out)
        status, out = self.call(f'/employer/jobs/{job_id}/applicants?status=shortlisted')
        self.assertEqual(len(out['applicants']), 1)
        app_id = out['applicants'][0]['id']
        status, out = self.call(f'/employer/jobs/{job_id}/questions/send', {'applicant_ids': [app_id]})
        self.assertEqual(status, 200, out)

        # another employer cannot see this job
        self.call('/auth/logout', {})
        self.login('+971503334444', role='employer', name='Other', company_name='Other Co')
        status, _ = self.call(f'/employer/jobs/{job_id}')
        self.assertEqual(status, 404)
        status, _ = self.call(f'/employer/applicants/{app_id}/decide', {'hired': True})
        self.assertEqual(status, 404)
        status, _ = self.call('/candidate/profile')
        self.assertEqual(status, 403)

        # candidate answers with a retake
        self.call('/auth/logout', {})
        self.login('+971501112222')
        status, out = self.call('/candidate/applications')
        app = out['applications'][0]
        self.assertEqual(app['status'], 'answer_questions')
        for q in app['questions']:
            for _take in range(2):
                status, out = self.call('/candidate/videos', {'kind': 'reply', 'applicant_id': app['id'],
                                                             'question_id': q['id']})
                self.assertEqual(status, 200, out)
                self.url_open(out['upload']['url'], data=b'answer', headers={'X-JabJob': '1'})
                self.call(f"/candidate/videos/{out['video']['id']}/complete", {'duration': 40, 'take_count': 2})
        status, out = self.call(f"/candidate/applications/{app['id']}/submit", {})
        self.assertEqual(status, 200, out)
        self.assertEqual(out['application']['status'], 'answers_sent')
        self.assertEqual(len([q for q in out['application']['questions'] if q['answer']]),
                         len(out['application']['questions']))

    def test_browse_jobs(self):
        Job = self.env['hr.job'].sudo()
        cat = self.env['jabjob.role'].sudo()
        front = cat.search([('name', '=', 'Front desk receptionist')], limit=1)
        barista = cat.search([('name', 'ilike', 'Barista')], limit=1)
        area = self.env['jabjob.area'].sudo().search([], limit=1)
        org = self.env['res.partner'].sudo().create({'name': 'Nile View Hotel', 'is_company': True})
        def job(name, role, state='published', **kw):
            return Job.create({'name': name, 'is_jabjob': True, 'employer_id': org.id, 'jabjob_role_id': role.id,
                               'jabjob_state': state, 'area_id': area.id, **kw})
        j_front = job('Front desk night shift', front, availability='shifts')
        j_bar = job('Barista, mornings', barista, availability='part_time')
        job('Hidden draft', front, state='draft')
        status, out = self.call('/public/jobs')
        self.assertEqual(status, 200, out)
        names = [j['title'] for j in out['jobs']]
        self.assertIn('Front desk night shift', names)
        self.assertNotIn('Hidden draft', names)
        status, out = self.call('/public/jobs?q=nile')
        self.assertEqual({j['title'] for j in out['jobs']} >= {'Front desk night shift', 'Barista, mornings'}, True)
        status, out = self.call(f'/public/jobs?role_id={barista.id}')
        self.assertEqual([j['title'] for j in out['jobs']], ['Barista, mornings'])
        status, out = self.call('/public/jobs?availability=shifts&q=nile')
        self.assertEqual([j['title'] for j in out['jobs']], ['Front desk night shift'])
        status, out = self.call(f'/public/jobs?city={area.city}&q=nile')
        self.assertEqual(len(out['jobs']), 2)
        # A candidate for front desk sees that job first, marked as a match
        self.login('+201001119999', role='candidate', name='Laila', consent=True)
        self.call('/candidate/profile', {'role_ids': [front.id]}, method='PUT')
        j_front.write({'create_date': '2020-01-01 00:00:00'})  # older, still ranked first
        status, out = self.call('/public/jobs?q=nile')
        self.assertEqual(out['jobs'][0]['title'], 'Front desk night shift')
        self.assertTrue(out['jobs'][0]['match'])
        self.assertFalse(out['jobs'][0]['applied'])
        self.assertTrue(j_bar)

    def test_switch_role(self):
        # One phone: an employer also tries the candidate side, and back
        self.login('+201001112233', role='employer', name='Adel', company_name='JabJob Test Co')
        status, out = self.call('/me')
        self.assertFalse(out['user']['other_role_ready'])
        status, out = self.call('/auth/role', {'role': 'candidate'})
        self.assertEqual(status, 400, out)  # consent needed the first time
        status, out = self.call('/auth/role', {'role': 'candidate', 'consent': True})
        self.assertEqual(status, 200, out)
        self.assertEqual(out['user']['role'], 'candidate')
        self.assertTrue(out['user']['candidate_id'])
        self.assertTrue(out['user']['other_role_ready'])
        status, out = self.call('/candidate/profile')
        self.assertEqual(status, 200, out)
        status, out = self.call('/employer/jobs')
        self.assertEqual(status, 403, out)
        status, out = self.call('/auth/role', {'role': 'employer'})
        self.assertEqual(out['user']['role'], 'employer')
        self.assertEqual(out['user']['company']['name'], 'JabJob Test Co')
        self.assertTrue(out['user']['other_role_ready'])
        # A candidate's first switch to employer asks for the company
        self.call('/auth/logout', {})
        self.login('+201001112244', role='candidate', name='Mona', consent=True)
        status, out = self.call('/auth/role', {'role': 'employer'})
        self.assertEqual(status, 400, out)
        status, out = self.call('/auth/role', {'role': 'employer', 'company_name': 'Mona Cafe'})
        self.assertEqual(out['user']['company']['name'], 'Mona Cafe')

    def test_code_by_sms_instead(self):
        # WhatsApp codes, no SMS gateway: no "Send by SMS instead" button
        with patch.dict(os.environ, {'JABJOB_OTP_CHANNEL': 'whatsapp'}):
            _s, out = self.call('/auth/otp/request', {'phone': '+201000000613'})
            self.assertEqual((out['channel'], out['sms_available']), ('whatsapp', False))
            _s, out = self.call('/auth/otp/request', {'phone': '+201000000613', 'channel': 'sms'})
            self.assertEqual(out['channel'], 'whatsapp')
            # With a real SMS gateway the button shows, and asking for SMS sends by SMS
            self.env['ir.config_parameter'].sudo().set_param('jabjob.sms_gateway', 'webhook')
            _s, out = self.call('/auth/otp/request', {'phone': '+201000000613'})
            self.assertEqual((out['channel'], out['sms_available'], out['resend_after']), ('whatsapp', True, 30))
            _s, out = self.call('/auth/otp/request', {'phone': '+201000000613', 'channel': 'sms'})
            self.assertEqual((out['channel'], out['sms_available']), ('sms', False))

    def test_csrf_header_required(self):
        res = self.url_open('/api/jabjob/auth/otp/request', data=json.dumps({'phone': '+971500000000'}),
                            headers={'Content-Type': 'application/json'})
        self.assertEqual(res.status_code, 403)

    def test_app_language(self):
        self.login('+201000000612', role='candidate', name='Lang', consent=True, lang='ar_001')
        user = self.env['res.users'].search([('login', '=', '+201000000612')])
        self.assertEqual(user.partner_id.jabjob_lang, 'ar')
        status, out = self.call('/auth/lang', {'lang': 'en'})
        self.assertEqual((status, out['lang']), (200, 'en'))
        status, out = self.call('/me')
        self.assertEqual(out['user']['lang'], 'en')
        # the installed app links its push token to the account
        self.assertEqual(self.call('/push/register', {'token': 'tok-1', 'platform': 'web'})[0], 400)
        self.assertEqual(self.call('/push/register', {'token': 'tok-1', 'platform': 'ios'})[0], 200)
        dev = self.env['jabjob.push.device'].search([('token', '=', 'tok-1')])
        self.assertEqual((dev.user_id, dev.platform), (user, 'ios'))
        self.call('/push/unregister', {'token': 'tok-1'})
        dev.invalidate_recordset()
        self.assertFalse(dev.active)

    def test_catalogue_in_arabic(self):
        status, out = self.call('/catalog?jjlang=ar')
        names = {r['name'] for r in out['roles']}
        self.assertIn('موظف استقبال', names)
        self.assertIn('دبي مارينا، دبي', {a['name'] for a in out['areas']})
        status, out = self.call('/catalog?jjlang=en')
        self.assertIn('Front desk receptionist', {r['name'] for r in out['roles']})

    def test_track_events(self):
        self.assertEqual(self.call('/track', {'name': 'hack'})[0], 400)
        status, _out = self.call('/track', {'name': 'job_link_view', 'platform': 'android', 'source': 'qr'})
        self.assertEqual(status, 200)
        ev = self.env['jabjob.event'].search([], limit=1)
        self.assertEqual((ev.name, ev.platform, ev.source, ev.role), ('job_link_view', 'android', 'qr', 'visitor'))

    def test_delete_account(self):
        self.login('+201000000611', role='candidate', name='Delete Me', consent=True)
        user = self.env['res.users'].search([('login', '=', '+201000000611')])
        cand = self.env['jabjob.candidate'].search([('user_id', '=', user.id)])
        status, out = self.call('/auth/delete-account', {'confirm': 'nope'})
        self.assertEqual(status, 400)
        status, out = self.call('/auth/delete-account', {'confirm': 'DELETE'})
        self.assertEqual(status, 200, out)
        user.invalidate_recordset()
        self.assertFalse(user.active)
        self.assertTrue(user.login.startswith('deleted-'))
        self.assertEqual(user.partner_id.name, 'Deleted user')
        self.assertFalse(user.partner_id.phone)
        self.assertFalse(cand.with_context(active_test=False).active)
        # The number can sign up again as a new person
        out = self.login('+201000000611', role='candidate', name='Back Again', consent=True)
        self.assertEqual(out['user']['name'], 'Back Again')
