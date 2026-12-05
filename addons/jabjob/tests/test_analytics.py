from odoo.tests.common import TransactionCase

from .common import make_candidate, make_employer


class TestAnalytics(TransactionCase):

    def test_numbers_per_day(self):
        Kpi = self.env['jabjob.kpi.day']
        Kpi.rebuild(days=1)
        before = Kpi.search([], limit=1).read()[0]
        _u, cand = make_candidate(self.env, '+201000000991', 'Counted')
        emp, org = make_employer(self.env, '+201000000992')
        job = self.env['hr.job'].create({'name': 'Cashier', 'is_jabjob': True, 'employer_id': org.id,
                                         'employer_user_id': emp.id,
                                         'jabjob_role_id': self.env.ref('jabjob.role_cashier').id,
                                         'question_ids': [(0, 0, {'text': 'Why cashier?'})]})
        job.action_jabjob_publish()
        app = self.env['jabjob.candidate'].create_application(cand, job)
        app.jabjob_decide(True)
        self.env['jabjob.event'].create({'name': 'job_link_view', 'job_id': job.id})
        self.env['jabjob.event'].create({'name': 'app_open', 'user_id': emp.id})
        Kpi.rebuild(days=1)
        row = Kpi.search([], limit=1)
        self.assertEqual(Kpi.search_count([('day', '=', row.day)]), 1)
        for field in ('new_candidates', 'new_employers', 'vesumes', 'jobs', 'applications', 'hires',
                      'job_link_views'):
            self.assertEqual(row[field] - before[field], 1, field)
        self.assertGreaterEqual(row.active_users, 1)
