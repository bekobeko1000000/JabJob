import json
from unittest.mock import patch

from odoo.tests import TransactionCase, tagged

from ..services import messaging
from .common import chat_job, make_employer


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@tagged('post_install', '-at_install', 'jabjob')
class TestCairoRoles(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.emp_user, cls.org = make_employer(cls.env, '+201000000101')

    def test_fifteen_templates_with_prompts(self):
        roles = self.env['jabjob.role'].search([('is_title', '=', False)])
        self.assertEqual(len(roles), 15)
        for role in roles:
            self.assertTrue(role.vesume_prompt, role.name)
            self.assertTrue(role.skill_ids, role.name)
            self.assertGreaterEqual(len(role.default_question_ids), 2, role.name)
        self.assertEqual(len(set(roles.mapped('vesume_prompt'))), 15)
        self.assertEqual(roles.filtered('is_casting'), self.env.ref('jabjob.role_actor'))

    def test_chat_picks_most_specific_role(self):
        cases = [
            ('We need 2 medical receptionists for our clinic in Heliopolis', 'role_medical_receptionist', 2),
            ('I need 5 German speaking call centre agents in Maadi', 'role_call_centre_euro', 5),
            ('Hiring 10 call centre agents in Nasr City, fluent English', 'role_call_centre', 10),
            ('3 receptionists for our office in New Cairo', 'role_receptionist', 3),
            ('We need a model for a fashion shoot in Zamalek', 'role_actor', 1),
        ]
        for text, xmlid, count in cases:
            job, _ = chat_job(self.env, self.emp_user, self.org, [text])
            self.assertEqual(job.jabjob_role_id, self.env.ref('jabjob.' + xmlid), text)
            self.assertEqual(job.headcount, count, text)
            self.assertEqual(job.vesume_prompt, job.jabjob_role_id.vesume_prompt, text)


@tagged('post_install', '-at_install', 'jabjob')
class TestMessaging(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Param = self.env['ir.config_parameter'].sudo()
        self.Outbox = self.env['jabjob.notification']
        env_patch = patch.dict('os.environ', {}, clear=False)
        env_patch.start()
        self.addCleanup(env_patch.stop)
        import os
        for k in [k for k in os.environ if k.startswith('JABJOB_') and ('GATEWAY' in k or 'FALLBACK' in k)]:
            del os.environ[k]

    def test_log_stub_is_default(self):
        msg = self.Outbox.notify(None, 'test', 'Hello', phone='+201001234567')
        self.assertEqual((msg.state, msg.gateway), ('sent', 'log'))

    def test_otp_code_never_stored(self):
        phone, code = self.env['jabjob.otp'].issue('+201001234568')
        msg = self.Outbox.search([('phone', '=', phone), ('kind', '=', 'otp')], limit=1)
        self.assertNotIn(code, msg.body)
        self.assertIn('••••••', msg.body)
        self.assertFalse(msg.retryable)

    def test_messages_follow_app_language(self):
        self.env['jabjob.otp'].issue('+201001234570', lang='ar')
        msg = self.Outbox.search([('phone', '=', '+201001234570'), ('kind', '=', 'otp')], limit=1)
        self.assertIn('كود JabJob', msg.body)
        partner = self.env['res.partner'].create({'name': 'Mona', 'phone': '+201001234571', 'jabjob_lang': 'ar'})
        from ..services import texts
        self.assertIn('مبروك', texts.text('hired', texts.lang_of(partner), job='Receptionist'))
        self.assertTrue(texts.text('hired', texts.lang_of(self.env['res.partner']), job='X').startswith('Congrat'))

    def test_otp_limits_and_countries(self):
        from odoo.exceptions import UserError
        from ..models.otp import OTP_MAX_PER_IP_HOUR, normalise_phone
        Otp = self.env['jabjob.otp']
        # Local Egyptian form gets the country code; other forms unchanged
        self.assertEqual(normalise_phone('0100 123 4567'), '+201001234567')
        self.assertEqual(normalise_phone('00971 50 111 2222'), '+971501112222')
        # Real SMS only to launch countries; test numbers (send=False) are not texted at all
        with self.assertRaises(UserError):
            Otp.issue('+447700900123')
        before = self.Outbox.search_count([])
        Otp.issue('+447700900124', send=False)
        self.assertEqual(self.Outbox.search_count([]), before)
        # Limits per hour: one address, and 5 per phone (real messages only)
        for i in range(OTP_MAX_PER_IP_HOUR):
            Otp.issue(f'+2010012{i:05d}', ip='203.0.113.9')
        with self.assertRaises(UserError):
            Otp.issue('+201009999999', ip='203.0.113.9')
        Otp.issue('+201009999999', ip='203.0.113.10')
        for i in range(5):
            Otp.issue('+201008888888', ip=f'203.0.114.{i}')
        with self.assertRaises(UserError):
            Otp.issue('+201008888888', ip='203.0.114.9')
        # Test numbers (code on screen) are not limited
        for i in range(25):
            Otp.issue('+201007777777', ip='203.0.113.9', send=False)

    def test_webhook_gateway(self):
        self.Param.set_param('jabjob.sms_gateway', 'webhook')
        self.Param.set_param('jabjob.webhook_url', 'https://sms.example/send')
        self.Param.set_param('jabjob.webhook_token', 'tok')
        with patch.object(messaging.urllib.request, 'urlopen', return_value=FakeResponse({'id': 'abc'})) as op:
            msg = self.Outbox.notify(None, 'test', 'Hi there', phone='+201001234569', channel='sms')
        req = op.call_args[0][0]
        self.assertEqual(req.full_url, 'https://sms.example/send')
        self.assertEqual(req.get_header('Authorization'), 'Bearer tok')
        self.assertEqual(json.loads(req.data)['to'], '+201001234569')
        self.assertEqual((msg.state, msg.provider_ref), ('sent', 'abc'))

    def test_twilio_whatsapp_request(self):
        self.Param.set_param('jabjob.whatsapp_gateway', 'twilio')
        for k, v in [('twilio_account_sid', 'AC1'), ('twilio_auth_token', 't'), ('twilio_whatsapp_from', '+14155238886')]:
            self.Param.set_param('jabjob.' + k, v)
        with patch.object(messaging.urllib.request, 'urlopen', return_value=FakeResponse({'sid': 'SM1'})) as op:
            msg = self.Outbox.notify(None, 'test', 'Shortlisted!', phone='+201001234570')
        req = op.call_args[0][0]
        self.assertIn('/Accounts/AC1/Messages.json', req.full_url)
        self.assertIn(b'To=whatsapp%3A%2B201001234570', req.data)
        self.assertEqual(msg.provider_ref, 'SM1')

    def test_wapilot_gateway(self):
        self.Param.set_param('jabjob.whatsapp_gateway', 'wapilot')
        self.Param.set_param('jabjob.wapilot_token', 'wt')
        self.Param.set_param('jabjob.wapilot_instance', 'jabjob1')
        ok = FakeResponse({'success': True, 'message_id': 'd175'})
        # QR instance: any text, chat id as number@c.us
        with patch.object(messaging.urllib.request, 'urlopen', return_value=ok) as op:
            msg = self.Outbox.notify(None, 'shortlist', 'You are shortlisted', phone='+201001234572')
        req = op.call_args[0][0]
        self.assertEqual(req.full_url, 'https://api.wapilot.net/api/v2/jabjob1/send-message')
        self.assertEqual(req.get_header('Token'), 'wt')
        self.assertEqual(req.get_header('Idempotency-key'), f'jabjob-{msg.id}')
        self.assertEqual(json.loads(req.data), {'chat_id': '201001234572@c.us', 'text': 'You are shortlisted'})
        self.assertEqual((msg.state, msg.gateway, msg.provider_ref), ('sent', 'wapilot', 'd175'))
        # Official instance: sign-in codes use the approved authentication template, sent first
        self.Param.set_param('jabjob.wapilot_mode', 'official')
        self.Param.set_param('jabjob.wapilot_otp_template', 'jabjob_login')
        with patch.dict('os.environ', {'JABJOB_OTP_CHANNEL': 'whatsapp'}), \
                patch.object(messaging.urllib.request, 'urlopen', return_value=ok) as op:
            phone, code = self.env['jabjob.otp'].issue('+201001234573')
        req = op.call_args[0][0]
        self.assertEqual(req.full_url, 'https://api.wapilot.net/api/v2/official/jabjob1/send-otp')
        self.assertEqual(json.loads(req.data), {'chat_id': '201001234573', 'otp': code, 'priority': 0, 'template': {
            'name': 'jabjob_login', 'language': {'code': 'en_US'}}})
        stored = self.Outbox.search([('phone', '=', phone), ('kind', '=', 'otp')], limit=1)
        self.assertEqual((stored.channel, stored.state), ('whatsapp', 'sent'))
        self.assertNotIn(code, stored.body)
        # A refusal is a failure, kept for retry
        with patch.object(messaging.urllib.request, 'urlopen', return_value=FakeResponse(
                {'success': False, 'message': 'The WhatsApp connection is not ready to send messages.'})):
            msg = self.Outbox.notify(None, 'shortlist', 'Hi', phone='+201001234574')
        self.assertEqual(msg.state, 'failed')
        self.assertIn('not ready', msg.error)

    def test_meta_otp_uses_authentication_template(self):
        self.Param.set_param('jabjob.whatsapp_gateway', 'meta')
        self.Param.set_param('jabjob.meta_token', 'mt')
        self.Param.set_param('jabjob.meta_phone_id', '555')
        self.Param.set_param('jabjob.meta_otp_template', 'jabjob_code')
        ok = FakeResponse({'messages': [{'id': 'wamid.1'}]})
        with patch.dict('os.environ', {'JABJOB_OTP_CHANNEL': 'whatsapp'}), \
                patch.object(messaging.urllib.request, 'urlopen', return_value=ok) as op:
            phone, code = self.env['jabjob.otp'].issue('+201001234575')
        req = op.call_args[0][0]
        self.assertEqual(req.full_url, 'https://graph.facebook.com/v21.0/555/messages')
        self.assertEqual(req.get_header('Authorization'), 'Bearer mt')
        sent = json.loads(req.data)
        self.assertEqual((sent['type'], sent['to'], sent['template']['name']), ('template', '201001234575', 'jabjob_code'))
        self.assertEqual(sent['template']['components'][0]['parameters'][0]['text'], code)
        self.assertEqual(sent['template']['components'][1]['sub_type'], 'url')
        self.assertEqual(sent['template']['components'][1]['parameters'][0]['text'], code)
        # Other messages stay free text
        with patch.object(messaging.urllib.request, 'urlopen', return_value=ok) as op:
            self.Outbox.notify(None, 'shortlist', 'Hi there', phone='+201001234575')
        self.assertEqual(json.loads(op.call_args[0][0].data)['text']['body'], 'Hi there')
        # Codes on the official sender, everything else still on the old gateway
        self.Param.set_param('jabjob.whatsapp_gateway', 'webhook')
        self.Param.set_param('jabjob.webhook_url', 'https://hook.example.com/x')
        self.Param.set_param('jabjob.otp_whatsapp_gateway', 'meta')
        with patch.dict('os.environ', {'JABJOB_OTP_CHANNEL': 'whatsapp'}), \
                patch.object(messaging.urllib.request, 'urlopen', return_value=ok) as op:
            self.env['jabjob.otp'].issue('+201001234579')
            self.assertTrue(op.call_args[0][0].full_url.startswith('https://graph.facebook.com/'))
            self.Outbox.notify(None, 'shortlist', 'Hi', phone='+201001234579')
            self.assertEqual(op.call_args[0][0].full_url, 'https://hook.example.com/x')

    def test_smsmisr_gateway(self):
        self.Param.set_param('jabjob.sms_gateway', 'smsmisr')
        self.Param.set_param('jabjob.smsmisr_username', 'u')
        self.Param.set_param('jabjob.smsmisr_password', 'p')
        self.Param.set_param('jabjob.smsmisr_sender', 'snd')
        with patch.object(messaging.urllib.request, 'urlopen',
                          return_value=FakeResponse({'code': '1901', 'SMSID': 77})) as op:
            msg = self.Outbox.notify(None, 'shortlist', 'مرحبا', phone='+201001234576', channel='sms')
        url = op.call_args[0][0].full_url
        self.assertTrue(url.startswith('https://smsmisr.com/api/SMS/?'), url)
        self.assertIn('mobile=201001234576', url)
        self.assertIn('language=2', url)
        self.assertEqual((msg.state, msg.gateway, msg.provider_ref), ('sent', 'smsmisr', '77'))
        # Codes use the OTP API when its template is set
        self.Param.set_param('jabjob.smsmisr_otp_template', 'tmpl')
        with patch.object(messaging.urllib.request, 'urlopen',
                          return_value=FakeResponse({'code': '4901'})) as op:
            phone, code = self.env['jabjob.otp'].issue('+201001234577')
        url = op.call_args[0][0].full_url
        self.assertTrue(url.startswith('https://smsmisr.com/api/OTP/?'), url)
        self.assertIn(f'otp={code}', url)
        self.assertIn('template=tmpl', url)
        # A refusal code is a failure
        with patch.object(messaging.urllib.request, 'urlopen', return_value=FakeResponse({'code': '1903'})):
            msg = self.Outbox.notify(None, 'shortlist', 'Hi', phone='+201001234578', channel='sms')
        self.assertEqual(msg.state, 'failed')
        self.assertIn('1903', msg.error)

    def test_failure_falls_back_to_sms_and_retry(self):
        self.Param.set_param('jabjob.whatsapp_gateway', 'meta')  # not configured -> fails
        msg = self.Outbox.notify(None, 'test', 'Hello', phone='+201001234571')
        self.assertEqual(msg.state, 'failed')
        self.assertIn('JABJOB_META_TOKEN', msg.error)
        self.Param.set_param('jabjob.sms_fallback', '1')
        self.Outbox._cron_retry_failed()
        self.assertEqual((msg.state, msg.channel, msg.attempts), ('sent', 'sms', 2))


@tagged('post_install', '-at_install', 'jabjob')
class TestOtpTestPhones(TransactionCase):

    def test_code_shown_only_for_listed_phones(self):
        from ..controllers.auth import _show_code
        with patch.dict('os.environ', {'JABJOB_OTP_TEST_PHONES': '+20 100 123 4567, junk, 00971501112222'}):
            import os
            os.environ.pop('JABJOB_OTP_DEBUG', None)
            self.env['ir.config_parameter'].sudo().set_param('jabjob.otp_debug', 'False')
            self.assertTrue(_show_code(self.env, '+201001234567'))
            self.assertTrue(_show_code(self.env, '+971501112222'))
            self.assertFalse(_show_code(self.env, '+201009999999'))
            # Local formats match too: testers type numbers the way they are used to
            self.assertTrue(_show_code(self.env, '01001234567'))
            self.assertTrue(_show_code(self.env, '0501112222'))
        with patch.dict('os.environ', {'JABJOB_OTP_TEST_PHONES': '"01001234567"'}):
            self.assertTrue(_show_code(self.env, '+201001234567'))
