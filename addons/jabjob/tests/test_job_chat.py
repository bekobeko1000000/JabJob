from odoo.tests import TransactionCase, tagged

from ..services import ai
from .common import chat_job, make_employer


@tagged('post_install', '-at_install', 'jabjob')
class TestJobChat(TransactionCase):
    """The built-in assistant understands what people really type on a phone, and never loops."""

    def setUp(self):
        super().setUp()
        self.emp, self.org = make_employer(self.env, '+201001130001')
        self.bdm = self.env['jabjob.role'].search([('name', '=', 'Business Development Manager')])

    def chat(self, *messages):
        return chat_job(self.env, self.emp, self.org, messages)

    def replies(self, job):
        return job.chat_message_ids.filtered(lambda m: m.author == 'assistant').mapped('body')

    def test_typos_and_short_forms(self):
        for text in ('Busienss development manager', 'Business dev manager', 'BDM', 'busness developmnt mangers',
                     'مدير تطوير أعمال'):
            job, result = self.chat(text)
            self.assertEqual(job.jabjob_role_id, self.bdm, text)
            self.assertNotIn('Which role', result['reply'], text)

    def test_typo_in_a_sentence(self):
        job, _ = self.chat('We need 3 recepionists for our hotel in Dubai Marina, fluent English, full time')
        self.assertEqual(job.jabjob_role_id, self.env.ref('jabjob.role_receptionist'))
        self.assertEqual(job.headcount, 3)

    def test_real_words_are_not_corrected(self):
        pairs = ai.RuleBasedJobChat(self.env)._role_words()
        for word in ('accountant', 'baker', 'trainer', 'driver'):
            self.assertEqual(ai.RuleBasedJobChat._fix_typos(pairs, word), word)

    def test_title_outside_the_catalogue(self):
        job, result = self.chat('I need a falcon handler in Maadi, full time, 9000 EGP a month')
        self.assertEqual(job.name, 'Falcon handler')
        self.assertFalse(job.jabjob_role_id)
        self.assertTrue(result['ready'])
        self.assertIn('Falcon handler', job.vesume_prompt)
        job.action_jabjob_publish()
        self.assertEqual(job.jabjob_state, 'published')

    def test_no_question_twice(self):
        job, result = self.chat('hello', 'I answered', 'falcon handler', 'somewhere nice', 'whenever', 'good money', 'soon')
        replies = self.replies(job)
        asked = [r for r in replies if not r.startswith('Here is')]
        self.assertEqual(len(asked), len(set(asked)), replies)
        self.assertEqual(job.name, 'Falcon handler')
        self.assertTrue(result['ready'])

    def test_role_named_later_refreshes_suggestions(self):
        job, _ = self.chat('Falcon handler', 'Sorry, I mean a receptionist')
        self.assertEqual(job.jabjob_role_id, self.env.ref('jabjob.role_receptionist'))
        self.assertNotIn('Falcon', ' '.join([job.name, job.vesume_prompt] + job.question_ids.mapped('text')))
        self.assertNotEqual(job.category_id, self.env.ref('jabjob.cat_other'))

    def test_edited_title_is_kept(self):
        job, _ = self.chat('Receptionist')
        job.name = 'Night receptionist'
        result = ai.RuleBasedJobChat(self.env).run(job, self.env['jabjob.chat.message'].history(job))
        self.assertEqual(result['job']['title'], 'Night receptionist')

    def test_currency(self):
        for text, code in [
            ('Barista in Dubai Marina, 5000 to 6000 AED', 'AED'),
            ('Barista in Maadi, 9000 LE a month', 'EGP'),
            ('Barista in Maadi, $900', 'USD'),
            ('Barista in Maadi, 9000 a month', 'EGP'),   # not named: the country's
            ('Barista in Deira, 5000 a month', 'AED'),
            ('Barista in Maadi, 9000 جنيه', 'EGP'),
        ]:
            job, _ = self.chat(text)
            self.assertEqual(job.pay_currency_id.name, code, text)
        # pay first, place later; then a correction
        job, _ = self.chat('Barista, 9000 a month', 'Maadi')
        self.assertEqual(job.pay_currency_id.name, 'EGP')
        job, _ = self.chat('Barista in Maadi, 9000 EGP', 'sorry, 500 USD')
        self.assertEqual(job.pay_currency_id.name, 'USD')

    def test_currency_words(self):
        self.assertEqual(ai.currency_in('people who are able to lead, 3 days'), '')
        self.assertEqual(ai.currency_in('AED9000'), 'AED')
        # an unknown code, or none, from the AI does not break the card
        job, _ = self.chat('Barista in Maadi, 9000 EGP')
        for code in ('', 'XXQ', None):
            ai.apply_job_card(self.env, job, {'title': 'Barista', 'pay_min': 9000, 'pay_currency': code})
            self.assertEqual(job.pay_currency_id.name, 'EGP')

    def test_thousands(self):
        job, _ = self.chat('Barista in Maadi, 15-20k a month')
        self.assertEqual((job.pay_min, job.pay_max), (15000, 20000))
