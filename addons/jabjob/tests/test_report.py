from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase

from .common import make_candidate, make_employer


class TestModeration(TransactionCase):

    def setUp(self):
        super().setUp()
        self.user, self.cand = make_candidate(self.env, '+201000000881', 'Reported Person')
        self.video = self.cand.best_vesume_id
        self.Report = self.env['jabjob.report']

    def test_three_people_hide_until_reviewed(self):
        self.Report.file('fake', ip='10.0.0.1', video=self.video)
        self.Report.file('fake', ip='10.0.0.1', video=self.video)  # same person again: ignored
        self.Report.file('spam', ip='10.0.0.2', video=self.video)
        self.assertEqual(self.video.state, 'published')
        self.assertEqual(self.Report.search_count([('video_id', '=', self.video.id)]), 2)
        rep = self.Report.file('offensive', ip='10.0.0.3', video=self.video, note='rude')
        self.assertEqual(self.video.state, 'hidden')
        self.assertTrue(rep.auto_hidden)
        # hidden videos leave the deck and the public card
        self.cand.invalidate_recordset()
        self.assertFalse(self.cand.best_vesume_id)
        # a moderator finds nothing wrong: it comes back and every report is closed
        rep.action_dismiss()
        self.assertEqual(self.video.state, 'published')
        self.assertEqual(set(self.Report.search([('video_id', '=', self.video.id)]).mapped('state')), {'dismissed'})

    def test_hide_tells_the_candidate_and_block(self):
        rep = self.Report.file('inappropriate', ip='10.0.0.9', video=self.video)
        rep.action_block_account()
        self.assertEqual(self.video.state, 'hidden')
        self.assertFalse(self.user.active)
        msg = self.env['jabjob.notification'].search([('kind', '=', 'video_hidden')], limit=1)
        self.assertEqual(msg.partner_id, self.cand.partner_id)
        with self.assertRaises(UserError):
            self.video.action_publish()  # the candidate cannot put it back up

    def test_job_reports_and_limits(self):
        emp, org = make_employer(self.env, '+201000000882')
        job = self.env['hr.job'].create({'name': 'Promoter', 'is_jabjob': True, 'employer_id': org.id,
                                         'employer_user_id': emp.id, 'jabjob_state': 'published'})
        for i in range(3):
            self.Report.file('fake', ip=f'10.1.0.{i}', job=job)
        self.assertEqual(job.jabjob_state, 'closed')
        with self.assertRaises(UserError):
            self.Report.file('nonsense', ip='10.1.1.1', job=job)
        with self.assertRaises(UserError):
            self.Report.file('fake', ip='10.1.1.1')
