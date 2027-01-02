"""Back office (JabJob staff), scheduled jobs, data left behind and the number of database queries.
Cases ADM-*, CRON-*, DATA-* and PERF-* in docs/qa."""
import os
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import make_candidate
from .qa_world import OWNER_A, PHONE_A, QaWorld


@tagged('post_install', '-at_install', 'jabjob', 'jabjob_qa')
class TestQaBackoffice(QaWorld):

    def setUp(self):
        super().setUp()
        new = self.env['res.users'].with_context(no_reset_password=True).create
        self.staff = new({'name': 'Staff', 'login': 'qa-staff', 'group_ids': [
            (6, 0, [self.env.ref('hr_recruitment.group_hr_recruitment_user').id])]})
        self.manager = new({'name': 'Manager', 'login': 'qa-manager', 'group_ids': [
            (6, 0, [self.env.ref('hr_recruitment.group_hr_recruitment_manager').id])]})

    def report(self, n, **target):
        Report = self.env['jabjob.report'].sudo()
        out = Report
        for i in range(n):
            out |= Report.file('fake', ip=f'10.0.0.{i + 1}', **target)
        return out

    # -- screens ---------------------------------------------------------------
    def test_adm_every_staff_screen_opens(self):
        """Every menu of the back office loads its views and its records for a manager."""
        mine = self.env['ir.model.data'].search([('module', '=', 'jabjob'), ('model', '=', 'ir.ui.menu')]).mapped('res_id')
        shown = self.env['ir.ui.menu'].with_user(self.manager).search([('id', 'in', mine)]).ids
        menus = self.env['ir.ui.menu'].browse(shown).filtered(
            lambda m: m.action and m.action._name == 'ir.actions.act_window')
        self.assertGreater(len(menus), 15)
        for m in menus:
            a = m.action
            Model = self.env[a.res_model].with_user(self.manager)
            with self.subTest(menu=m.complete_name):
                views = Model.get_views([(v, t) for v, t in a.views])
                self.assertTrue(views['views'])
                for kind, view in views['views'].items():
                    self.assertTrue(view['arch'], kind)
                shown = [f for f in views['models'][a.res_model]['fields'] if f in Model._fields][:40]
                Model.web_search_read([], {f: {} for f in shown}, limit=5)      # what the web client asks for

    def test_qa_37_message_lists_open(self):
        """A field called "read" had replaced the ORM's read(): these lists crashed for staff."""
        for model in ('jabjob.notification', 'jabjob.message', 'jabjob.inbox'):
            self.env[model].with_user(self.manager).web_search_read([], {'create_date': {}}, limit=3)
            self.assertTrue(callable(self.env[model].read), model)

    def test_adm_rights(self):
        """Who may do what in the back office; a portal person reaches no model at all."""
        pay = self.env['jabjob.payment'].search([], limit=1) or self.env['jabjob.payment'].create({
            'employer_id': self.org_a.id, 'plan_id': self.env['jabjob.plan'].search([], limit=1).id,
            'months': 1, 'amount': 100, 'currency': 'EGP'})
        with self.assertRaises(AccessError):
            pay.with_user(self.staff).write({'state': 'paid'})
        pay.with_user(self.manager).write({'state': 'refunded'})
        for model in ('jabjob.otp',):
            with self.assertRaises(AccessError):
                self.env[model].with_user(self.manager).search([])
        with self.assertRaises(AccessError):
            self.env['jabjob.consent'].with_user(self.staff).search([])
        for user in (self.user_a, self.owner_a):
            for name in self.env.registry:
                model = self.env[name]
                if name.startswith('jabjob.') and not model._abstract:
                    with self.subTest(model=name, user=user.name), self.assertRaises(AccessError):
                        model.with_user(user).search([], limit=1).read(['id'])
                        model.with_user(user).check_access('read')

    # -- moderation ------------------------------------------------------------
    def test_adm_report_hide_and_bring_back(self):
        reps = self.report(3, video=self.vesume)
        self.assertEqual(self.vesume.state, 'hidden')
        reps[0].with_user(self.staff).action_dismiss()
        self.assertEqual(self.vesume.state, 'published')
        self.assertEqual(set(reps.mapped('state')), {'dismissed'})
        self.assertEqual(reps[0].reviewed_by, self.staff)

    def test_qa_31_dismiss_from_a_late_report(self):
        """A report that came in after the content was already hidden is as good as the others."""
        self.report(3, video=self.vesume)
        late = self.env['jabjob.report'].file('fake', ip='10.0.0.9', video=self.vesume)
        late.with_user(self.staff).action_dismiss()
        self.assertEqual(self.vesume.state, 'published')

    def test_qa_32_blocked_account_disappears(self):
        """Blocking an account ends its session, keeps the phone out and takes everything it posted down."""
        self.login(PHONE_A)
        self.call('/candidate/profile')
        second = self.env['jabjob.video'].create({
            'candidate_id': self.cand_a.id, 'kind': 'vesume', 'storage_backend': 'local',
            'role_id': self.vesume.role_id.id})
        second.store_local(b'x', 'video/webm')
        second.mark_uploaded(duration=40)
        second.action_publish()
        self.report(1, video=self.vesume).with_user(self.staff).action_block_account()
        self.assertFalse(self.user_a.active)
        self.assertEqual(self.raw('/candidate/profile').status_code, 401)
        code = self.raw('/auth/otp/request', {'phone': PHONE_A})
        if code.status_code == 200:
            res = self.raw('/auth/otp/verify', {'phone': PHONE_A, 'code': code.json().get('debug_code'),
                                                'role': 'candidate', 'name': 'Again'})
            self.assertNotEqual(res.status_code, 200, res.text[:300])
        self.assertNotIn(second.state, ('published',), 'another video of a blocked person is still public')
        # and an employer: all their jobs, not only the reported one
        job2 = self.make_job(self.owner_a, self.org_a)
        self.report(1, job=self.job).with_user(self.staff).action_block_account()
        self.assertFalse(self.owner_a.active)
        self.assertNotEqual(job2.jabjob_state, 'published', 'another job of a blocked employer is still open')

    def test_adm_verification(self):
        with patch.dict(os.environ, {'JABJOB_VERIFY_EMPLOYERS': '1'}):
            self.org_b.jabjob_verified = False
            self.login(OWNER_A)
            self.org_a.jabjob_verified = False
            waiting = self.make_job(self.owner_a, self.org_a)
            self.assertEqual(waiting.jabjob_state, 'pending')
            self.org_a.with_user(self.manager).action_jabjob_reject_verification()
            self.assertEqual(waiting.jabjob_state, 'pending')
            self.org_a.with_user(self.manager).action_jabjob_verify()
            self.assertEqual(waiting.jabjob_state, 'published')
            self.assertTrue(self.call('/employer/company')['verification']['verified'])

    def test_qa_33_a_verified_company_keeps_its_name(self):
        """The tick says "we checked this company": the name it was given for can't be swapped afterwards."""
        self.login(OWNER_A)
        self.org_a.jabjob_verified = True
        res = self.raw('/employer/company', {'name': 'Famous Bank', 'city': 'Cairo'})
        self.assertEqual(self.org_a.name, 'Alpha Hotel')
        self.assertEqual(res.status_code, 400)
        self.call('/employer/company', {'name': 'Alpha Hotel', 'city': 'Cairo'})     # saving the form is fine
        self.assertEqual(self.org_a.city, 'Cairo')
        self.org_a.jabjob_verified = False
        self.call('/employer/company', {'name': 'Alpha Hotels'})
        self.assertEqual(self.org_a.name, 'Alpha Hotels')

    def test_adm_broadcast_only_to_people_who_agreed(self):
        self.user_b.partner_id.jabjob_marketing_ok = True
        b = self.env['jabjob.broadcast'].with_user(self.staff).create(
            {'name': 'News', 'body_en': 'Hello', 'audience': 'candidates', 'marketing': True})
        b.action_send()
        got = self.env['jabjob.inbox'].search([('kind', '=', 'broadcast')]).mapped('user_id')
        self.assertIn(self.user_b, got)
        self.assertNotIn(self.user_a, got)
        self.assertNotIn(self.owner_a, got)

    # -- a recording that never arrived -----------------------------------------
    def test_qa_34_video_that_was_never_uploaded(self):
        self.login(PHONE_A)
        with patch.dict(os.environ, {'JABJOB_STORAGE': 's3'}):
            made = self.call('/candidate/videos', {
                'kind': 'vesume', 'mime_type': 'video/webm', 'role_id': self.vesume.role_id.id})['video']
        with patch('odoo.addons.jabjob.services.storage.size_of', return_value=0, create=True):
            self.call(f'/candidate/videos/{made["id"]}/complete', {'duration': 40}, status=400)
        self.assertEqual(self.env['jabjob.video'].browse(made['id']).state, 'draft')
        with patch('odoo.addons.jabjob.services.storage.size_of', return_value=5000, create=True):
            self.call(f'/candidate/videos/{made["id"]}/complete', {'duration': 40})

    def test_qa_35_confidential_chat_has_no_name(self):
        """A job posted without the company's name must not give the recruiter's own name away in the chat."""
        self.job.confidential = True
        self.env['jabjob.swipe'].do_swipe(self.job, self.cand_a, 'right', self.owner_a)
        self.login(OWNER_A)
        self.call(f'/chats/{self.app.id}', {'body': 'Hello there'})
        self.login(PHONE_A)
        text = self.raw(f'/chats/{self.app.id}').text
        self.assertIn('Hello there', text)
        self.assertNotIn('Owner A', text)
        self.assertNotIn('Alpha Hotel', text)

    def test_qa_39_interview_length_makes_sense(self):
        self.login(OWNER_A)
        for asked, kept in ((-30, 5), (100000, 480), (45, 45)):
            start = (fields.Datetime.now() + timedelta(days=3)).strftime('%Y-%m-%d %H:%M:%S')
            slots = self.call(f'/employer/jobs/{self.job.id}/slots', {
                'slots': [{'start': start, 'duration_minutes': asked}]})['slots']
            self.assertIn(kept, [x['duration_minutes'] for x in slots])
            self.assertFalse([x for x in slots if not 5 <= x['duration_minutes'] <= 480])

    def test_qa_40_team_invites_have_a_daily_limit(self):
        self.login(OWNER_A)
        codes = [self.raw('/employer/team/invite', {'phone': f'+2010333344{i:02d}', 'role': 'viewer'}).status_code
                 for i in range(22)]
        self.assertEqual(codes[0], 200)
        self.assertEqual(codes[-1], 400)

    # -- scheduled jobs ---------------------------------------------------------
    def test_cron_all_run(self):
        crons = self.env['ir.cron'].with_context(active_test=False).search([('cron_name', 'like', 'JabJob:')])
        self.assertEqual(len(crons), 13)
        for c in crons:
            with self.subTest(cron=c.cron_name), patch.object(type(self.env.cr), 'commit', lambda *a: None):
                c.ir_actions_server_id.with_user(c.user_id).run()

    # -- orphans ----------------------------------------------------------------
    def test_data_no_orphans_after_deleting_everything(self):
        """Both sides delete their account: no candidate, video file, open job or live session is left."""
        self.user_a.jabjob_delete_account()
        self.owner_a.jabjob_delete_account()
        self.env.flush_all()
        self.assertFalse(self.env['jabjob.candidate'].with_context(active_test=False).search(
            [('partner_id', '=', self.user_a.partner_id.id), ('active', '=', True)]))
        self.assertFalse(self.env['jabjob.video'].search(
            [('candidate_id', '=', self.cand_a.id), ('state', '!=', 'deleted')]))
        self.assertFalse(self.env['ir.attachment'].search([
            ('res_model', '=', 'jabjob.video'), ('res_id', 'in', [self.vesume.id, self.reply.id])]))
        self.env.cr.execute("""SELECT tc.table_name, kcu.column_name, ccu.table_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu USING (constraint_name, table_schema)
            JOIN information_schema.constraint_column_usage ccu USING (constraint_name, table_schema)
            WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_name LIKE 'jabjob%'""")
        links = self.env.cr.fetchall()
        self.assertGreater(len(links), 50)
        for table, column, target in links:
            self.env.cr.execute(f'SELECT count(*) FROM "{table}" a LEFT JOIN "{target}" b ON a."{column}" = b.id '
                                f'WHERE a."{column}" IS NOT NULL AND b.id IS NULL')
            self.assertEqual(self.env.cr.fetchone()[0], 0, f'{table}.{column}')

    # -- performance --------------------------------------------------------------
    def queries(self, path, data=None):
        self.env.flush_all()
        self.env.invalidate_all()
        before = self.env.cr.sql_log_count
        self.call(path, data)
        return self.env.cr.sql_log_count - before

    def test_perf_queries_do_not_grow(self):
        """10 more applicants and 10 more jobs may not multiply the queries of the busiest screens."""
        paths = [('/employer/dashboard', None), ('/employer/jobs', None),
                 (f'/employer/jobs/{self.job.id}/applicants', None),
                 (f'/employer/jobs/{self.job.id}/deck', {}), ('/employer/talent', None), ('/chats', None)]
        self.login(OWNER_A)
        for p in paths:
            self.queries(*p)        # warm caches
        few = {p[0]: self.queries(*p) for p in paths}
        pub = self.queries('/public/jobs')
        for i in range(10):
            _u, c = make_candidate(self.env, f'+2010222200{i:02d}', f'More {i}')
            self.env['jabjob.candidate'].create_application(c, self.job)
            self.make_job(self.owner_a, self.org_a)
        many = {p[0]: self.queries(*p) for p in paths}
        many['/public/jobs'], few['/public/jobs'] = self.queries('/public/jobs'), pub
        out = {k: (few[k], many[k], round((many[k] - few[k]) / 10, 1)) for k in many}
        print('PERF queries (few, many, per extra record):', out)
        for k, (_a, _b, each) in out.items():
            self.assertLess(each, 12, f'{k}: {out[k]}')
