import json
import os
import re
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged

from .common import chat_job, future, make_candidate, make_employer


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
        status, out = self.call(f'/videos/{vid}/link')
        self.assertEqual((status, out['play_url'], out['processing']), (200, f'/api/jabjob/videos/{vid}/stream', 'pending'))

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

        # a fresh play link follows the same rules as the video itself
        status, _ = self.call(f'/videos/{vid}/link')
        self.assertEqual(status, 200)
        status, _ = self.call('/videos/999999/link')
        self.assertEqual(status, 404)

        # another employer cannot see this job
        self.call('/auth/logout', {})
        status, _ = self.call(f'/videos/{vid}/link')
        self.assertEqual(status, 404, 'video numbers must not lead strangers to a video')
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

    def verify(self, phone, **data):
        code = self.call('/auth/otp/request', {'phone': phone})[1]['debug_code']
        return self.call('/auth/otp/verify', {'phone': phone, 'code': code, **data})

    def test_one_number_one_side(self):
        """A phone number is an employer or a candidate, never both."""
        phone, other = '+201001112233', '+201001112244'
        # a new number that comes from a job link (side known, no name yet) gets the sign-up form
        self.assertTrue(self.verify(phone, role='candidate')[1].get('needs_signup'))
        self.login(phone, role='employer', name='Adel', company_name='JabJob Test Co')
        self.assertEqual(self.call('/candidate/profile')[0], 403)
        self.assertEqual(self.call('/auth/role', {'role': 'candidate', 'consent': True})[0], 403)
        # signing in, or signing up again, as a candidate with this number: refused, and still an employer
        for extra in ({}, {'name': 'Adel', 'consent': True, 'open_side': True}):
            status, out = self.verify(phone, role='candidate', **extra)
            self.assertEqual((status, out.get('other_side')), (200, 'employer'), out)
        self.assertEqual(self.call('/candidate/profile')[0], 403)
        user = self.env['res.users'].search([('login', '=', phone)])
        self.assertFalse(self.env['jabjob.candidate'].search([('user_id', '=', user.id)]))
        # nobody learns which side a number is on without its code
        status, out = self.call('/auth/otp/verify', {'phone': phone, 'code': '000000', 'role': 'candidate'})
        self.assertEqual((status, 'other_side' in out), (401, False))
        self.assertEqual(self.verify(phone, role='employer')[1]['user']['company']['name'], 'JabJob Test Co')
        # and the other way round
        self.call('/auth/logout', {})
        self.login(other, role='candidate', name='Mona', consent=True)
        self.assertEqual(self.verify(other, role='employer', company_name='Mona Cafe')[1]['other_side'], 'candidate')
        self.assertEqual(self.call('/employer/jobs')[0], 403)

    def test_old_account_with_both_sides(self):
        """From before the rule: the account stays an employer, and the candidate side is closed."""
        phone = '+201001112277'
        self.login(phone, role='employer', name='Adel', company_name='JabJob Test Co')
        user = self.env['res.users'].search([('login', '=', phone)])
        self.env['jabjob.candidate'].create({'partner_id': user.partner_id.id, 'user_id': user.id})
        self.assertEqual(self.verify(phone, role='candidate')[1]['other_side'], 'employer')
        self.assertEqual(self.call('/candidate/profile')[0], 403)

    def test_team_invite_needs_an_employer_number(self):
        self.login('+201001112288', role='candidate', name='Mona', consent=True)
        self.call('/auth/logout', {})
        self.login('+201001112299', role='employer', name='Rana', company_name='Rana Co')
        self.assertEqual(self.call('/employer/team/invite', {'phone': '+201001112288', 'role': 'viewer'})[0], 400)

    def _walk(self, prefix):
        """Status of every endpoint under a prefix for the signed-in session."""
        out = {}
        for rule in self.env['ir.http'].routing_map().iter_rules():
            if not rule.rule.startswith('/api/jabjob' + prefix):
                continue
            path = re.sub(r'<(\w+:)?\w+>', '1', rule.rule)
            for method in set(rule.methods or ['GET']) - {'HEAD', 'OPTIONS'}:
                res = self.url_open(path, data=None if method in ('GET', 'DELETE') else '{}', method=method,
                                    headers={'Content-Type': 'application/json', 'X-JabJob': '1'})
                out[f'{method} {path}'] = res.status_code
        return out

    def test_sides_are_closed_to_each_other(self):
        """Every employer endpoint refuses a candidate, and every candidate endpoint refuses an employer."""
        self.login('+201001112255', role='candidate', name='Mona', consent=True)
        seen = self._walk('/employer/')
        self.assertGreater(len(seen), 40)
        self.assertEqual(seen.pop('GET /api/jabjob/employer/jobs/1/export'), 404)  # a file link, not JSON
        self.assertEqual({k: v for k, v in seen.items() if v != 403}, {})
        self.call('/auth/logout', {})
        self.login('+201001112266', role='employer', name='Rana', company_name='Rana Co')
        seen = self._walk('/candidate/')
        self.assertGreater(len(seen), 30)
        self.assertEqual({k: v for k, v in seen.items() if v != 403}, {})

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
        self.assertEqual(self.call('/track', {'name': 'camera_error', 'platform': 'ios', 'source': 'app:NotAllowedError'})[0], 200)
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

    def _employer_with_hiring(self, phone):
        """An employer signed in to the app, with a live job, an applicant, an interview time and a booking."""
        out = self.login(phone, role='employer', name='Boss', company_name='Delete Co', consent=True)
        self.assertEqual(out['user']['role'], 'employer')
        user = self.env['res.users'].search([('login', '=', phone)])
        org = user.partner_id.commercial_partner_id
        org.jabjob_verified = True
        user.partner_id.write({'email': 'boss@delete.test', 'jabjob_email_verified': True})
        job, _res = chat_job(self.env, user, org, [
            'I need a receptionist in Dubai Marina, full time, 9000 AED, fluent English'])
        job.jabjob_state = 'published'
        _cuser, cand = make_candidate(self.env, '+201000000655', 'Applicant')
        app = self.env['jabjob.candidate'].create_application(cand, job)
        slot = self.env['jabjob.slot'].create({'job_id': job.id, 'start': future()})
        return user, org, job, app, slot

    def test_delete_employer_account(self):
        user, org, job, app, slot = self._employer_with_hiring('+201000000622')
        slot.book(app)
        waiting = job.copy({'name': 'Waiting', 'employer_id': org.id, 'is_jabjob': True})
        waiting.jabjob_state = 'pending'
        status, out = self.call('/auth/delete-account', {'confirm': 'DELETE'})
        self.assertEqual(status, 200, out)
        self.env.invalidate_all()
        self.assertFalse(user.active)
        self.assertEqual(job.jabjob_state, 'closed')
        self.assertEqual(waiting.jabjob_state, 'closed', 'must not go live later with nobody behind it')
        self.assertIsNone(self.call('/me')[1]['user'])
        out = self.login('+201000000622', role='employer', name='New Boss', company_name='New Co', consent=True)
        self.assertEqual(out['user']['name'], 'New Boss')

    def test_failed_deletion_keeps_the_person_signed_in(self):
        self.login('+201000000633', role='employer', name='Boss', company_name='Stay Co', consent=True)
        with patch.object(type(self.env['res.users']), 'jabjob_delete_account', side_effect=UserError('Not now')):
            status, out = self.call('/auth/delete-account', {'confirm': 'DELETE'})
        self.assertEqual((status, out['error']['message']), (400, 'Not now'))
        self.assertEqual(self.call('/me')[1]['user']['name'], 'Boss')
