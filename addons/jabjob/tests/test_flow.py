from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from .common import chat_job, future, make_candidate, make_employer


@tagged('post_install', '-at_install', 'jabjob')
class TestHiringFlow(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.emp_user, cls.org = make_employer(env, '+971500000001')
        cls.sara_user, cls.sara = make_candidate(env, '+971500000010', 'Sara')
        cls.omar_user, cls.omar = make_candidate(env, '+971500000011', 'Omar', english='basic')
        cls.lina_user, cls.lina = make_candidate(env, '+971500000012', 'Lina', area='jabjob.area_jlt')
        cls.cairo_user, cls.cairo = make_candidate(env, '+201000000013', 'Mona', area='jabjob.area_maadi')

    def test_01_job_chat_builds_card(self):
        job, result = chat_job(self.env, self.emp_user, self.org, [
            'I need 3 receptionists for our Dubai Marina hotel, fluent English, start next month',
            'Full time shifts, 9,000 to 11,000 AED per month',
        ])
        self.assertEqual(job.jabjob_role_id, self.env.ref('jabjob.role_receptionist'))
        self.assertEqual(job.headcount, 3)
        self.assertEqual(job.area_id, self.env.ref('jabjob.area_dubai_marina'))
        self.assertEqual(job.language_req_ids.language_id.code, 'en')
        self.assertEqual(job.language_req_ids.min_level, 'fluent')
        self.assertEqual((job.pay_min, job.pay_max), (9000, 11000))
        self.assertEqual(job.availability, 'full_time')
        self.assertTrue(job.start_by)
        self.assertEqual(len(job.question_ids), 3)
        self.assertTrue(job.vesume_prompt)
        self.assertTrue(result['ready'])

    def test_02_full_flow(self):
        job, _ = chat_job(self.env, self.emp_user, self.org, [
            'I need 2 receptionists in Dubai Marina, fluent English, full time, 9000 to 11000 AED a month'])
        with self.assertRaises(UserError):
            self.env['jabjob.swipe'].do_swipe(job, self.sara, 'right', self.emp_user)
        job.action_jabjob_publish()

        # Sara applies with the job link; others are found in search.
        app_sara = self.env['jabjob.candidate'].create_application(self.sara, job)
        self.assertEqual(app_sara.jabjob_status, 'sent')
        self.assertEqual(app_sara.vesume_id.state, 'published')

        total, rows = self.env['jabjob.swipe'].deck(job)
        cands = [r[0] for r in rows]
        self.assertEqual(cands[0], self.sara, 'applicants come first')
        self.assertIn(self.lina, cands, 'nearby area in the same city passes the radius filter')
        self.assertNotIn(self.omar, cands, 'basic English fails the fluent filter')
        self.assertNotIn(self.cairo, cands, 'other city is filtered out')

        # Swipe right on Sara, right on Lina (from search), then undo Lina.
        self.env['jabjob.swipe'].do_swipe(job, self.sara, 'right', self.emp_user)
        self.assertEqual(app_sara.jabjob_status, 'shortlisted')
        _swipe, app_lina = self.env['jabjob.swipe'].do_swipe(job, self.lina, 'right', self.emp_user)
        self.assertEqual(app_lina.jabjob_origin, 'search')
        self.env['jabjob.swipe'].undo_last(job, self.emp_user)
        self.assertFalse(app_lina.exists(), 'undo removes an applicant created by the swipe')
        total2, rows2 = self.env['jabjob.swipe'].deck(job)
        self.assertIn(self.lina, [r[0] for r in rows2], 'undone candidate is back in the deck')
        # Swipe left on Lina: no applicant is created for someone who never applied.
        self.env['jabjob.swipe'].do_swipe(job, self.lina, 'left', self.emp_user)
        self.assertFalse(self.env['hr.applicant'].with_context(active_test=False).search(
            [('job_id', '=', job.id), ('jabjob_candidate_id', '=', self.lina.id)]))

        # Video questions
        app_sara.jabjob_send_questions()
        self.assertEqual(app_sara.jabjob_status, 'answer_questions')
        self.assertTrue(app_sara.questions_deadline)
        with self.assertRaises(UserError):
            app_sara.jabjob_submit_replies()
        for q in job.question_ids:
            take = self.env['jabjob.video'].create({
                'candidate_id': self.sara.id, 'kind': 'reply', 'applicant_id': app_sara.id,
                'question_id': q.id, 'question_text': q.text, 'storage_backend': 'local'})
            take.store_local(b'x', 'video/webm')
            take.mark_uploaded(duration=45, take_count=2)
        app_sara.jabjob_submit_replies()
        self.assertEqual(app_sara.jabjob_status, 'answers_sent')
        app_sara.jabjob_rate(rating=5, notes='Great with guests')
        self.assertEqual(app_sara.priority, '3')

        # Round 2
        slot = self.env['jabjob.slot'].create({'job_id': job.id, 'start': future(), 'location': 'Hotel lobby'})
        with self.assertRaises(UserError):
            app_sara.jabjob_book_slot(slot)
        app_sara.jabjob_invite_round2()
        self.assertEqual(app_sara.jabjob_status, 'round2')
        app_sara.jabjob_book_slot(slot)
        self.assertEqual(slot.applicant_id, app_sara)
        self.assertEqual(slot.event_id.applicant_id, app_sara)

        # Hire
        app_sara.jabjob_decide(True)
        self.assertEqual(app_sara.jabjob_status, 'hired')
        self.assertTrue(app_sara.date_closed)
        kinds = self.env['jabjob.notification'].search([('partner_id', '=', self.sara.partner_id.id)]).mapped('kind')
        for kind in ('questions', 'round2', 'round2_booked', 'hired'):
            self.assertIn(kind, kinds)

    def test_03_left_swipe_on_applicant_and_undo(self):
        job, _ = chat_job(self.env, self.emp_user, self.org, ['2 receptionists in Dubai Marina, 9000 AED'])
        job.action_jabjob_publish()
        app = self.env['jabjob.candidate'].create_application(self.sara, job)
        self.env['jabjob.swipe'].do_swipe(job, self.sara, 'left', self.emp_user)
        app = app.with_context(active_test=False)
        self.assertFalse(app.active)
        self.assertEqual(app.jabjob_status, 'not_selected')
        self.env['jabjob.swipe'].undo_last(job, self.emp_user)
        self.assertTrue(app.active)
        self.assertEqual(app.jabjob_status, 'sent')

    def test_04_casting_guardrail(self):
        job, _ = chat_job(self.env, self.emp_user, self.org, ['We need an actress in Maadi, Cairo for a TV role'])
        self.assertEqual(job.jabjob_role_id, self.env.ref('jabjob.role_actor'))
        self.assertTrue(job.is_casting)
        job.write({'casting_gender': 'female', 'casting_age_min': 20, 'casting_age_max': 30})
        from ..services import matching
        self.assertNotIn('gender', matching.normalise_filters(job, {}), 'no casting filters before approval')
        job.action_approve_casting()
        self.assertEqual(matching.normalise_filters(job, {})['gender'], 'female')
        # A non-casting job never exposes casting filters, even if set.
        rec, _ = chat_job(self.env, self.emp_user, self.org, ['receptionist in Dubai Marina'])
        rec.write({'casting_gender': 'female', 'casting_approved': True})
        self.assertNotIn('gender', matching.normalise_filters(rec, {'gender': 'female'}))

    def test_05_delete_video(self):
        vesume = self.sara.vesume_ids
        vesume.action_delete()
        self.assertEqual(vesume.state, 'deleted')
        self.assertFalse(vesume.attachment_id)
        self.assertFalse(self.sara.best_vesume_id)

    def test_06_otp(self):
        Otp = self.env['jabjob.otp']
        phone, code = Otp.issue('+20 100 555 1234')
        self.assertEqual(phone, '+201005551234')
        self.assertFalse(Otp.verify(phone, '000000' if code != '000000' else '111111'))
        self.assertTrue(Otp.verify(phone, code, consume=False))
        self.assertTrue(Otp.verify(phone, code))
        self.assertFalse(Otp.verify(phone, code), 'a code works once')
