from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from .common import make_candidate, make_employer


@tagged('post_install', '-at_install')
class TestDemoData(TransactionCase):

    def test_load_and_remove(self):
        user, org = make_employer(self.env, '+201001112233', 'Owner', 'Real Co')
        self.env['jabjob.candidate'].create({'partner_id': user.partner_id.id, 'user_id': user.id})
        real_user, real_cand = make_candidate(self.env, '+201001112244', 'Real Candidate')
        Demo = self.env['jabjob.demo']
        with patch('odoo.addons.jabjob.services.messaging.send') as send:
            summary = Demo.action_load(phone='01001112233')
            self.assertFalse(send.called, 'demo data must never send WhatsApp or SMS')
        self.assertEqual(summary['companies'], 10)
        self.assertGreater(summary['applications'], 150)
        self.assertIn('demo jobs', summary['your_account'])
        self.assertTrue(Demo.is_loaded())
        own = self.env['hr.job'].search([('employer_id', '=', org.id), ('jabjob_demo', '=', True)])
        self.assertEqual(len(own), 3)
        # demo jobs do not use up the real company's plan
        self.assertEqual(self.env['jabjob.subscription'].usage(org)['jobs'], 0)
        statuses = set(self.env['hr.applicant'].with_context(active_test=False).search(
            [('jabjob_demo', '=', True)]).mapped('jabjob_status'))
        for status in ('sent', 'shortlisted', 'answer_questions', 'answers_sent', 'round2', 'offer', 'hired',
                       'not_selected', 'withdrawn'):
            self.assertIn(status, statuses)
        # later messages to demo people stay on the server too
        demo_app = self.env['hr.applicant'].search([('jabjob_demo', '=', True)]).filtered(
            lambda a: a.jabjob_status == 'round2')[:1]
        with patch('odoo.addons.jabjob.services.messaging.send') as send:
            self.env['jabjob.notification'].notify(demo_app.partner_id, 'chat', 'hello', applicant=demo_app)
            self.assertFalse(send.called)

        counts = Demo.action_remove()
        self.assertEqual(counts['companies'], 10)
        self.assertFalse(Demo.is_loaded())
        Applicant = self.env['hr.applicant'].with_context(active_test=False)
        self.assertFalse(Applicant.search_count([('jabjob_demo', '=', True)]))
        self.assertFalse(self.env['hr.job'].search_count([('jabjob_demo', '=', True)]))
        self.assertTrue(user.exists() and org.exists() and real_cand.exists())
        self.assertTrue(real_cand.best_vesume_id)
