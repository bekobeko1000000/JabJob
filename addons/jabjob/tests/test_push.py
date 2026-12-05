import base64
import json
from unittest.mock import MagicMock, patch

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa, utils

from odoo.tests.common import TransactionCase

from ..services import push


def _unb64(s):
    return base64.urlsafe_b64decode(s + '=' * (-len(s) % 4))


class FakeResponse:
    def __init__(self, status, data=None, text=''):
        self.status_code, self._data, self.text, self.headers = status, data or {}, text, {'apns-id': 'a1'}

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 300:
            raise RuntimeError(self.status_code)


class TestPush(TransactionCase):

    def setUp(self):
        super().setUp()
        push._cache.clear()
        self.rsa = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pem = self.rsa.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                     serialization.NoEncryption()).decode()
        self.ec = ec.generate_private_key(ec.SECP256R1())
        p8 = self.ec.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                   serialization.NoEncryption()).decode()
        env = {
            'JABJOB_FCM_CREDENTIALS': json.dumps({'project_id': 'jabjob-test', 'client_email': 'push@x.iam',
                                                  'private_key': pem,
                                                  'token_uri': 'https://oauth2.googleapis.com/token'}),
            'JABJOB_APNS_KEY': p8, 'JABJOB_APNS_KEY_ID': 'KEY123', 'JABJOB_APNS_TEAM_ID': 'TEAM42',
        }
        p = patch.dict('os.environ', env)
        p.start()
        self.addCleanup(p.stop)
        self.user = self.env['res.users'].create({'name': 'Mona', 'login': 'mona-push', 'phone': '+201001234590'})
        self.Device = self.env['jabjob.push.device']

    def test_android_via_firebase(self):
        calls = []

        def fake_post(url, **kw):
            calls.append((url, kw))
            if 'oauth2' in url:
                return FakeResponse(200, {'access_token': 'ya29.t', 'expires_in': 3600})
            return FakeResponse(200, {'name': 'projects/jabjob-test/messages/1'})

        self.Device.register(self.user, 'fcm-token-1', 'android')
        with patch.object(push.requests, 'post', side_effect=fake_post):
            sent = self.Device.notify_partner(self.user.partner_id, 'hired', 'Congratulations!')
        self.assertEqual(sent, 1)
        # Google's service-account token: an RS256 JWT signed with the account's key
        header, claims, sig = calls[0][1]['data']['assertion'].split('.')
        self.rsa.public_key().verify(_unb64(sig), f'{header}.{claims}'.encode(), padding.PKCS1v15(), hashes.SHA256())
        self.assertEqual(json.loads(_unb64(claims))['scope'], 'https://www.googleapis.com/auth/firebase.messaging')
        url, kw = calls[1]
        self.assertEqual(url, 'https://fcm.googleapis.com/v1/projects/jabjob-test/messages:send')
        self.assertEqual(kw['headers']['Authorization'], 'Bearer ya29.t')
        msg = kw['json']['message']
        self.assertEqual((msg['token'], msg['notification']['body'], msg['data']['path']),
                         ('fcm-token-1', 'Congratulations!', '/me/applications'))

    def test_iphone_via_apple_and_dead_tokens(self):
        dev = self.Device.register(self.user, 'apns-token-1', 'ios')
        client = MagicMock()
        client.__enter__.return_value = client
        client.post.return_value = FakeResponse(200)
        with patch('httpx.Client', return_value=client) as make:
            self.assertEqual(self.Device.notify_partner(self.user.partner_id, 'round2', 'Round 2!'), 1)
        self.assertTrue(make.call_args.kwargs['http2'])
        url = client.post.call_args.args[0]
        headers = client.post.call_args.kwargs['headers']
        self.assertEqual(url, 'https://api.push.apple.com/3/device/apns-token-1')
        self.assertEqual(headers['apns-topic'], 'com.jabjob.app')
        # Apple's provider token: ES256 over header.claims, raw r||s signature
        header, claims, sig = headers['authorization'].split(' ')[1].split('.')
        raw = _unb64(sig)
        der = utils.encode_dss_signature(int.from_bytes(raw[:32], 'big'), int.from_bytes(raw[32:], 'big'))
        self.ec.public_key().verify(der, f'{header}.{claims}'.encode(), ec.ECDSA(hashes.SHA256()))
        self.assertEqual(json.loads(_unb64(header))['kid'], 'KEY123')
        # Apple says the app was removed: the phone is switched off, nothing raises
        client.post.return_value = FakeResponse(410, text='{"reason":"Unregistered"}')
        with patch('httpx.Client', return_value=client):
            self.assertEqual(self.Device.notify_partner(self.user.partner_id, 'round2', 'Again'), 0)
        self.assertFalse(dev.active)

    def test_register_moves_phone_between_accounts(self):
        other = self.env['res.users'].create({'name': 'Ali', 'login': 'ali-push'})
        self.Device.register(self.user, 'shared-phone', 'android')
        dev = self.Device.register(other, 'shared-phone', 'android')
        self.assertEqual(self.Device.search_count([('token', '=', 'shared-phone')]), 1)
        self.assertEqual(dev.user_id, other)
        self.Device.unregister(other, 'shared-phone')
        self.assertFalse(dev.active)

    def test_notification_also_pushes(self):
        self.Device.register(self.user, 'fcm-token-2', 'android')
        with patch.object(self.env.registry['jabjob.push.device'], 'notify_partner', return_value=1) as np:
            self.env['jabjob.notification'].notify(self.user.partner_id, 'hired', 'Hi')
            self.env['jabjob.otp'].issue('+201001234591')  # sign-in codes never go by push
        self.assertEqual(np.call_count, 1)
