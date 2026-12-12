from odoo.tests.common import TransactionCase, tagged

from ..services.job_titles import CATEGORIES, iter_titles


@tagged('post_install', '-at_install', 'jabjob')
class TestJobTitles(TransactionCase):

    def test_all_industries_loaded_with_arabic(self):
        Role = self.env['jabjob.role']
        titles = Role.search([('is_title', '=', True)])
        self.assertGreaterEqual(len(titles), 600)
        self.assertGreaterEqual(self.env['jabjob.category'].search_count([]), 40)
        for xmlid, _en, ar, _seq in CATEGORIES:
            self.assertEqual(self.env.ref(f'jabjob.{xmlid}').with_context(lang='ar_001').name, ar)
        acc = Role.search([('name', '=', 'Accountant')])
        self.assertEqual(acc.category_id, self.env.ref('jabjob.cat_accounting'))
        self.assertEqual(acc.with_context(lang='ar_001').name, 'محاسب')
        self.assertFalse(titles.filtered(lambda r: not r.category_id))
        # the 15 role templates stay templates
        self.assertEqual(Role.search_count([('is_title', '=', False)]), 15)
        self.assertEqual(len(list(iter_titles())), len(titles))

    def test_loader_is_idempotent(self):
        before = self.env['jabjob.role'].search_count([])
        self.env['jabjob.category']._jabjob_load_titles()
        self.assertEqual(self.env['jabjob.role'].search_count([]), before)

    def test_generic_prompt_and_questions(self):
        nurse = self.env['jabjob.role'].search([('name', '=', 'Nurse')])
        self.assertIn('Nurse', nurse.jj_prompt())
        self.assertEqual(len(nurse.jj_questions()), 2)
        self.assertTrue(nurse.with_context(lang='ar_001').jj_prompt().startswith('عرّف'))
        recep = self.env.ref('jabjob.role_receptionist')
        self.assertEqual(recep.jj_prompt(), recep.vesume_prompt)
