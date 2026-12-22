from unittest.mock import patch

from odoo.tests import TransactionCase, tagged

from ..services import ai
from .common import chat_job, make_candidate, make_employer


@tagged('post_install', '-at_install', 'jabjob')
class TestDescription(TransactionCase):
    """Every published job has a description, and messages carry a link that opens the right screen."""

    def setUp(self):
        super().setUp()
        self.emp, self.org = make_employer(self.env, '+201001120001', company='Secret Hotel')

    def job(self, text='I need 3 receptionists in Dubai Marina, fluent English, full time, 8000 to 10000 AED'):
        return chat_job(self.env, self.emp, self.org, [text])[0]

    def test_publish_writes_one(self):
        job = self.job()
        self.assertFalse(job._plain(job.description))
        job.action_jabjob_publish()
        text = job._plain(job.description)
        self.assertIn('Dubai Marina', text)
        self.assertIn('full time', text)
        # the page shows these itself, when the employer allows it
        self.assertNotIn('Secret Hotel', text)
        self.assertNotIn('8000', text.replace(',', ''))

    def test_arabic(self):
        job = self.job()
        self.env['jabjob.chat.message'].create({'job_id': job.id, 'author': 'employer', 'body': 'عايز موظفين استقبال'})
        job.jabjob_write_description()
        self.assertIn('مطلوب', job._plain(job.description))

    def test_own_text_is_kept(self):
        job = self.job()
        job.jabjob_write_description()
        job.headcount = 7
        job.jabjob_write_description()
        self.assertIn('7 people', job._plain(job.description))  # still ours: refreshed
        job.description = '<p>My own words</p>'
        job.jabjob_write_description()
        ai.apply_job_card(self.env, job, {'title': 'X', 'description': 'From the chat'})
        self.assertEqual(job._plain(job.description), 'My own words')

    def test_text_from_chat_is_escaped(self):
        job = self.job()
        ai.apply_job_card(self.env, job, {'title': 'X', 'description': 'Greet guests\n- <script>x</script>'})
        self.assertNotIn('<script', str(job.description))
        self.assertIn('Greet guests', str(job.description))

    def test_message_link(self):
        job = self.job()
        job.action_jabjob_publish()
        _user, cand = make_candidate(self.env, '+201001120002', 'Link Test')
        app = self.env['jabjob.candidate'].create_application(cand, job)
        with patch.dict('os.environ', {'JABJOB_APP_ORIGIN': 'https://app.example.com'}):
            app.jabjob_shortlist()
        msg = self.env['jabjob.notification'].search([('applicant_id', '=', app.id)], limit=1)
        self.assertTrue(msg.body.endswith(f'\nhttps://app.example.com/me/applications/{app.id}'), msg.body)
        note = self.env['jabjob.inbox'].search([('applicant_id', '=', app.id), ('kind', '=', 'shortlisted')], limit=1)
        self.assertNotIn('http', note.body)  # the app opens it by itself
