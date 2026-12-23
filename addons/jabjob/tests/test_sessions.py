"""Staying signed in, and the limits around sign-in codes."""
import json
import time

from odoo.http import root
from odoo.tests import HttpCase, TransactionCase, tagged

from ..models.ir_http import APP_SESSION_LIFETIME, LIFETIME_PARAM

HOUR = 3600
DAY = 24 * HOUR


@tagged('post_install', '-at_install', 'jabjob')
class TestStaySignedIn(HttpCase):

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param('jabjob.otp_debug', 'True')

    def call(self, path, data=None):
        return self.url_open('/api/jabjob' + path, data=json.dumps(data) if data is not None else None,
                             headers={'Content-Type': 'application/json', 'X-JabJob': '1'}, allow_redirects=False)

    def sign_in(self, phone='+201005550001'):
        code = self.call('/auth/otp/request', {'phone': phone}).json()['debug_code']
        res = self.call('/auth/otp/verify', {'phone': phone, 'code': code, 'role': 'candidate', 'name': 'Mona'})
        self.assertEqual(res.status_code, 200, res.text)
        return self.opener.cookies['session_id']

    def age(self, sid, seconds):
        session = root.session_store.get(sid)
        session['create_time'] = time.time() - seconds
        root.session_store.save(session)

    def test_lifetime_is_90_days(self):
        self.assertEqual(self.env['ir.config_parameter'].sudo().get_param(LIFETIME_PARAM), str(APP_SESSION_LIFETIME))

    def test_same_session_renewed_after_hours_and_weeks(self):
        sid = self.sign_in()
        for age in (4 * HOUR, 30 * DAY):
            self.age(sid, age)
            res = self.call('/me')
            self.assertTrue(res.json()['user'])
            # the id stays the same, so a lost reply signs nobody out, and the cookie starts again
            self.assertEqual(res.cookies.get('session_id'), sid)
            self.assertIn(f'Max-Age={APP_SESSION_LIFETIME}', res.headers['Set-Cookie'])
            self.assertLess(time.time() - root.session_store.get(sid)['create_time'], 60)
        self.assertNotIn('Set-Cookie', self.call('/me').headers, 'no need to renew on every call')

    def test_sign_out_still_ends_the_session(self):
        sid = self.sign_in()
        self.call('/auth/logout', {})
        self.opener.cookies.set('session_id', sid, domain='127.0.0.1')
        self.assertIsNone(self.call('/me').json()['user'])

    def test_signed_out_is_json_not_a_login_page(self):
        res = self.call('/candidate/applications')
        self.assertEqual((res.status_code, res.json()['error']['code']), (401, 'signed_out'))

    def test_staff_keep_seven_days(self):
        self.authenticate('admin', 'admin')
        sid = self.session.sid
        self.age(sid, 6 * DAY)
        self.assertEqual(self.call('/me').json()['user']['role'], 'staff')
        self.authenticate('admin', 'admin')
        self.age(self.session.sid, 8 * DAY)
        self.assertIsNone(self.call('/me').json()['user'])

    def test_wrong_codes_are_counted(self):
        phone = '+201005550002'
        code = self.call('/auth/otp/request', {'phone': phone}).json()['debug_code']
        wrong = '000000' if code != '000000' else '111111'
        for _i in range(5):
            self.assertEqual(self.call('/auth/otp/verify', {'phone': phone, 'code': wrong}).status_code, 401)
        self.assertEqual(self.call('/auth/otp/verify', {'phone': phone, 'code': code}).status_code, 401)
        code = self.call('/auth/otp/request', {'phone': phone}).json()['debug_code']
        self.assertEqual(self.call('/auth/otp/verify', {'phone': phone, 'code': code}).status_code, 200)


@tagged('post_install', '-at_install', 'jabjob')
class TestLateCode(TransactionCase):

    def test_first_code_works_after_send_again(self):
        Otp = self.env['jabjob.otp']
        phone, first = Otp.issue('+201005550003', send=False)
        _phone, second = Otp.issue(phone, send=False)
        self.assertTrue(Otp.verify(phone, first))
        self.assertFalse(Otp.verify(phone, second), 'one sign-in uses up every code')
