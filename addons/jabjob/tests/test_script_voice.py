import base64
import os
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from odoo.tests import HttpCase, TransactionCase, tagged

from ..controllers import candidate as candidate_ctrl
from ..services import ai
from .test_api import TestApi

ROUGH = ('um so hi my name is Mona I I worked at a hotel front desk for two years uh doing check in and '
         'reservations and you know I speak English and Arabic and I like helping guests')


@tagged('post_install', '-at_install', 'jabjob')
class TestScriptPolish(TransactionCase):

    def test_bounds_follow_pace(self):
        self.assertEqual(ai.script_bounds(120), (60, 120))
        self.assertEqual(ai.script_bounds(500), (90, 180))  # pace is clamped to 70-180
        self.assertEqual(ai.script_bounds('x'), (65, 130))

    def test_basic_polish_removes_fillers_and_fits(self):
        with patch.dict(os.environ, {'ANTHROPIC_API_KEY': ''}), \
                patch.object(ai, '_claude_key', return_value=None):
            out = ai.tidy_script(self.env, ROUGH, wpm=130)
        self.assertNotIn(' um ', f' {out.lower()} ')
        self.assertNotIn(' uh ', f' {out.lower()} ')
        self.assertNotIn('I I ', out)
        self.assertTrue(out.startswith('So hi my name is Mona'))
        self.assertTrue(out.endswith('.'))
        long = ' '.join(['I like helping guests at the front desk.'] * 40)
        with patch.object(ai, '_claude_key', return_value=None):
            cut = ai.tidy_script(self.env, long, wpm=100)
        self.assertLessEqual(len(cut.split()), 100)
        self.assertTrue(cut.endswith('.'))

    def _with_claude(self, reply):
        client = MagicMock()
        client.beta.messages.create.return_value = SimpleNamespace(
            stop_reason='end_turn', content=[SimpleNamespace(type='text', text=reply)])
        fake = SimpleNamespace(Anthropic=MagicMock(return_value=client))
        return patch.dict('sys.modules', {'anthropic': fake}), patch.object(ai, '_claude_key', return_value='k'), client

    def test_claude_clean_up_is_kept_when_it_stays_natural(self):
        mod, key, client = self._with_claude('Hi, my name is Mona. I worked at a hotel front desk for two years, '
                                             'doing check-in and reservations.')
        with mod, key:
            out = ai.tidy_script(self.env, ROUGH, wpm=130)
        self.assertTrue(out.startswith('Hi, my name is Mona.'))
        system = client.beta.messages.create.call_args.kwargs['system']
        self.assertIn('Never', system)
        self.assertIn('Egyptian colloquial', system)

    def test_claude_output_that_inflates_is_dropped(self):
        inflated = ('Good morning! I am Mona, a dedicated hospitality professional with over 5 years of '
                    'outstanding guest relations experience across luxury hotels, fluent in English, Arabic '
                    'and French, recognised for exceptional leadership, ' * 3)
        mod, key, _client = self._with_claude(inflated)
        with mod, key:
            out = ai.tidy_script(self.env, ROUGH, wpm=130)
        self.assertNotIn('dedicated', out)
        self.assertTrue(out.startswith('So hi my name is Mona'))
        # new numbers are refused even when short
        mod, key, _client = self._with_claude('Hi, I am Mona with 5 years at a hotel front desk.')
        with mod, key:
            out = ai.tidy_script(self.env, ROUGH, wpm=130)
        self.assertNotIn('5 years', out)

    def test_fit_words_arabic_sentence_end(self):
        text = 'أنا اسمي منى. اشتغلت في الاستقبال سنتين. بحب أساعد الضيوف؟ ' * 10
        out = ai.fit_words(text, 20)
        self.assertLessEqual(len(out.split()), 20)
        self.assertTrue(out.endswith(('.', '؟')))


@tagged('post_install', '-at_install', 'jabjob')
class TestDictateApi(HttpCase):
    call = TestApi.call
    login = TestApi.login

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param('jabjob.otp_debug', 'True')
        candidate_ctrl._HITS.clear()

    def _candidate(self):
        self.login('+201000005551', role='candidate', name='Mona Dictate', consent=True)

    def test_dictate_off_without_key(self):
        self._candidate()
        with patch.dict(os.environ, {'JABJOB_STT': 'none'}):
            status, out = self.call('/candidate/script/dictate')
            self.assertEqual((status, out), (200, {'enabled': False}))
            status, out = self.call('/candidate/script/dictate', {'audio': base64.b64encode(b'x' * 900).decode()})
        self.assertEqual(status, 503)
        self.assertEqual(out['error']['code'], 'stt_off')

    def test_dictate_returns_text(self):
        self._candidate()
        calls = []

        def fake(env, data, mime, lang=None, filename=None):
            calls.append((len(data), mime, lang, filename))
            return 'انا اسمي منى واشتغلت في الاستقبال', []

        with patch.dict(os.environ, {'JABJOB_STT': 'elevenlabs', 'JABJOB_STT_API_KEY': 'k'}), \
                patch.object(ai, 'transcribe_bytes', side_effect=fake):
            status, out = self.call('/candidate/script/dictate')
            self.assertTrue(out['enabled'])
            audio = base64.b64encode(b'a' * 2000).decode()
            status, out = self.call('/candidate/script/dictate',
                                    {'audio': audio, 'mime_type': 'audio/mp4', 'language_code': 'ar'})
            self.assertEqual(status, 200, out)
            self.assertIn('منى', out['text'])
            self.assertEqual(calls[0], (2000, 'audio/mp4', 'ar', 'voice.m4a'))
            # empty recordings are refused before any paid call
            status, out = self.call('/candidate/script/dictate', {'audio': base64.b64encode(b'a').decode()})
            self.assertEqual(status, 400)
            self.assertEqual(len(calls), 1)

    def test_employer_sees_ai_tidied_script(self):
        self._candidate()
        role = self.env.ref('jabjob.role_receptionist')
        status, out = self.call('/candidate/videos', {'kind': 'vesume', 'role_id': role.id, 'script': 'Hi, I am Mona.',
                                                      'script_ai': True})
        self.assertEqual(status, 200, out)
        self.assertTrue(out['video']['script_ai'])
        status, out = self.call('/candidate/videos', {'kind': 'vesume', 'role_id': role.id, 'script': 'Hi, I am Mona.'})
        self.assertFalse(out['video']['script_ai'])
        status, out = self.call('/candidate/videos', {'kind': 'vesume', 'role_id': role.id, 'script': '',
                                                      'script_ai': True})
        self.assertFalse(out['video']['script_ai'])

    def test_polish_endpoint_and_limit(self):
        self._candidate()
        with patch.object(ai, '_claude_key', return_value=None):
            status, out = self.call('/candidate/script/tidy', {'script': ROUGH, 'wpm': 130})
            self.assertEqual(status, 200, out)
            self.assertIn('Mona', out['script'])
            for _ in range(29):
                self.call('/candidate/script/tidy', {'script': 'hi', 'wpm': 130})
            status, out = self.call('/candidate/script/tidy', {'script': 'hi', 'wpm': 130})
        self.assertEqual(status, 429)
