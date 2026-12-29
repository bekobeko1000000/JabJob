import os
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from odoo.tests import HttpCase, tagged

from ..services import ai
from .test_api import TestApi

OWN_JD = """We are looking for a warehouse supervisor for our store in Maadi.
- Run the morning shift and check every delivery against the order
- Train new staff and plan the weekly rota with the branch manager
- Report missing stock every Thursday
You will work six days a week and you will answer to the operations manager directly."""


@tagged('post_install', '-at_install', 'jabjob')
class TestJobSlides(HttpCase):
    """Posting a job as slides: say or paste a description, change it, add questions."""

    def login(self, phone, **signup):
        code = self.call('/auth/otp/request', {'phone': phone})['debug_code']
        self.call('/auth/otp/verify', {'phone': phone, 'code': code, **signup})

    def call(self, path, data=None, status=200, method=None):
        got, out = TestApi.call(self, path, data, method)
        self.assertEqual(got, status, out)
        return out

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param('jabjob.otp_debug', 'True')
        self.no_key = patch.object(ai, '_claude_key', return_value=None)
        self.no_key.start()
        self.addCleanup(self.no_key.stop)
        self.login('+201001140001', role='employer', name='Slide Boss', company_name='Slide Co', consent=True)

    def start(self, message=OWN_JD):
        return self.call('/employer/jobs/chat', {'message': message})['job']

    def claude(self, reply):
        client = MagicMock()
        client.beta.messages.create.return_value = SimpleNamespace(
            stop_reason='end_turn', content=[SimpleNamespace(type='text', text=reply)])
        fake = SimpleNamespace(Anthropic=MagicMock(return_value=client))
        return patch.dict('sys.modules', {'anthropic': fake}), patch.object(ai, '_claude_key', return_value='k'), client

    def test_own_description_is_kept(self):
        job = self.start()
        rec = self.env['hr.job'].browse(job['id'])
        self.assertIn('check every delivery against the order', job['description'])
        self.assertIn('Report missing stock every Thursday', job['description'])
        # a later short message changes the card, not their text
        self.call('/employer/jobs/chat', {'job_id': job['id'], 'message': '9000 EGP a month'})
        rec.invalidate_recordset()
        self.assertIn('Report missing stock', rec.description)
        self.assertEqual(rec.pay_min, 9000)

    def test_title_comes_from_the_first_line(self):
        self.assertEqual(self.start(OWN_JD.replace('We are looking for a warehouse supervisor', 'Falcon handler'))['title'],
                         'Falcon handler')

    def test_short_message_still_gives_a_description(self):
        self.assertIn('Falcon handler', self.start('Falcon handler')['description'])

    def test_rewrite_is_not_saved(self):
        job = self.start()
        url = f"/employer/jobs/{job['id']}/write"
        mod, key, client = self.claude('Shorter text')
        with mod, key:
            out = self.call(url, {'part': 'description', 'text': 'Long text', 'note': 'make it shorter'})
        self.assertEqual(out['text'], 'Shorter text')
        self.assertIn('make it shorter', client.beta.messages.create.call_args.kwargs['messages'][0]['content'])
        rec = self.env['hr.job'].browse(job['id'])
        rec.invalidate_recordset()
        self.assertNotIn('Shorter text', rec.description)

    def test_rewrite_without_the_assistant_says_so(self):
        job = self.start()
        out = self.call(f"/employer/jobs/{job['id']}/write",
                        {'part': 'description', 'text': 'Long text', 'note': 'make it shorter'}, status=503)
        self.assertIn('not available', str(out))

    def test_question_without_the_assistant(self):
        job = self.start()
        url = f"/employer/jobs/{job['id']}/write"
        self.assertEqual(self.call(url, {'part': 'question', 'note': 'um how do you count stock?'})['text'],
                         'How do you count stock?')
        first = self.call(url, {'part': 'question'})['text']
        second = self.call(url, {'part': 'question', 'others': [first]})['text']
        self.assertTrue(first and second)
        self.assertNotEqual(first, second)

    def test_question_from_the_assistant(self):
        job = self.start()
        mod, key, client = self.claude('"How do you handle a late delivery?"')
        with mod, key:
            out = self.call(f"/employer/jobs/{job['id']}/write",
                            {'part': 'question', 'note': 'late deliveries', 'others': ['Why this job?']})
        self.assertEqual(out['text'], 'How do you handle a late delivery?')
        self.assertIn('Why this job?', client.beta.messages.create.call_args.kwargs['messages'][0]['content'])

    def test_a_job_the_catalogue_does_not_know_can_be_published(self):
        job = self.start('hello')
        rec = self.env['hr.job'].browse(job['id'])
        rec.write({'jabjob_role_id': False, 'category_id': False})
        self.call(f"/employer/jobs/{job['id']}", {'title': 'Kite repairer', 'questions': ['Why kites?']})
        rec.invalidate_recordset()
        self.assertEqual(rec.category_id, self.env.ref('jabjob.cat_other'))

    def test_dictate(self):
        with patch.dict(os.environ, {'JABJOB_STT': 'none'}):
            self.assertFalse(self.call('/employer/dictate')['enabled'])
