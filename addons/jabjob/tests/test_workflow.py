"""The hiring workflow has no dead ends: every step has a next one for both sides."""
import os
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from .common import chat_job, future, make_candidate, make_employer


@tagged('post_install', '-at_install', 'jabjob')
class TestWorkflow(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.emp_user, cls.org = make_employer(env, '+971500600001')
        cls.sara_user, cls.sara = make_candidate(env, '+971500600010', 'Sara')
        cls.omar_user, cls.omar = make_candidate(env, '+971500600011', 'Omar', english='basic')
        cls.job, _ = chat_job(env, cls.emp_user, cls.org, [
            'I need 1 receptionist in Dubai Marina, fluent English, full time, 9000 to 11000 AED a month'])
        cls.job.headcount = 1
        cls.job.action_jabjob_publish()
        cls.Swipe = env['jabjob.swipe']
        cls.App = env['hr.applicant'].with_context(active_test=False)

    def _apply(self, cand):
        return self.env['jabjob.candidate'].create_application(cand, self.job)

    def _sent(self, app, kind):
        return self.env['jabjob.notification'].search([('applicant_id', '=', app.id), ('kind', '=', kind)])

    def _told(self, kind, user=None):
        return self.env['jabjob.inbox'].search([('user_id', '=', (user or self.emp_user).id), ('kind', '=', kind)])

    def _answer(self, app, submit=True):
        for q in app.jabjob_missing_questions():
            take = self.env['jabjob.video'].create({
                'candidate_id': app.jabjob_candidate_id.id, 'kind': 'reply', 'applicant_id': app.id,
                'question_id': q.id, 'question_text': q.text, 'storage_backend': 'local'})
            take.store_local(b'x', 'video/webm')
            take.mark_uploaded(duration=20)
        if submit:
            app.jabjob_submit_replies()

    def _slot(self, hours=48):
        return self.env['jabjob.slot'].create({'job_id': self.job.id, 'start': future(hours)})

    def test_publish_without_company_papers_waits_instead_of_failing(self):
        job = self.job.copy({'jabjob_state': 'draft'})
        job.jabjob_set_questions(['Tell us about yourself'])
        with patch.dict(os.environ, {'JABJOB_VERIFY_EMPLOYERS': '1'}):
            job.action_jabjob_publish()
            self.assertEqual(job.jabjob_state, 'pending')
            self.org.action_jabjob_verify()
        self.assertEqual(job.jabjob_state, 'published')

    def test_everyone_who_applied_is_in_the_deck(self):
        self.assertNotIn(self.omar, [r[0] for r in self.Swipe.deck(self.job)[1]])
        self._apply(self.omar)
        self.assertIn(self.omar, [r[0] for r in self.Swipe.deck(self.job)[1]])
        # a filter the employer sets by hand still works on applicants
        native = {'languages': [{'code': 'en', 'min_level': 'native'}]}
        self.assertNotIn(self.omar, [r[0] for r in self.Swipe.deck(self.job, native)[1]])

    def test_editing_questions_keeps_recorded_answers(self):
        app = self._apply(self.sara)
        app.jabjob_shortlist()
        app.jabjob_send_questions()
        self._answer(app, submit=False)
        texts = self.job.question_ids.mapped('text')
        ids = self.job.question_ids.ids
        self.job.jabjob_set_questions(list(reversed(texts)))
        self.assertEqual(self.job.question_ids.ids, list(reversed(ids)))
        self.assertEqual(app.reply_video_ids.question_id, self.job.question_ids)
        self.job.jabjob_set_questions(texts[:1] + ['A new question'])
        self.assertEqual(self.job.question_ids.mapped('text'), texts[:1] + ['A new question'])

    def test_steps_do_not_go_backwards(self):
        app = self._apply(self.sara)
        app.jabjob_shortlist()
        app.jabjob_send_questions()
        self._answer(app)
        with self.assertRaises(UserError):
            app.jabjob_send_questions()
        app.jabjob_invite_round2()
        app.jabjob_shortlist()
        self.assertEqual(app.jabjob_status, 'round2')
        with self.assertRaises(UserError):
            app.jabjob_send_questions()
        app.jabjob_decide(True)
        for call in (app.jabjob_invite_round2, app.jabjob_reject, lambda: app.jabjob_decide(False)):
            with self.assertRaises(UserError):
                call()
        self.assertEqual(app.jabjob_status, 'hired')

    def test_left_swipe_message_waits_for_undo(self):
        app = self._apply(self.sara)
        self.Swipe.do_swipe(self.job, self.sara, 'left', self.emp_user)
        self.assertEqual(app.jabjob_status, 'not_selected')
        self.assertFalse(self._sent(app, 'not_selected'))
        self.Swipe.undo_last(self.job, self.emp_user)
        self.assertEqual(app.jabjob_status, 'sent')
        self.assertFalse(app.reject_notify_at)
        self.Swipe.do_swipe(self.job, self.sara, 'left', self.emp_user)
        app.reject_notify_at = fields.Datetime.now() - timedelta(minutes=1)
        self.env['hr.applicant']._cron_followups()
        self.env['hr.applicant']._cron_followups()
        self.assertEqual(len(self._sent(app, 'not_selected')), 1)

    def test_undo_is_refused_once_the_candidate_moved_on(self):
        self.Swipe.do_swipe(self.job, self.sara, 'right', self.emp_user)
        app = self.App.search([('job_id', '=', self.job.id), ('jabjob_candidate_id', '=', self.sara.id)])
        app.jabjob_send_questions()
        with self.assertRaises(UserError):
            self.Swipe.undo_last(self.job, self.emp_user)
        self.assertTrue(app.exists())

    def test_bring_back(self):
        app = self._apply(self.sara)
        app.jabjob_reject(reason='pay')
        app.jabjob_bring_back()
        self.assertEqual(app.jabjob_status, 'shortlisted')
        self.assertFalse(app.not_selected_reason)
        self.assertTrue(self._sent(app, 'shortlisted'))
        app.jabjob_withdraw()
        with self.assertRaises(UserError):
            app.jabjob_bring_back()

    def test_withdraw_then_apply_again(self):
        app = self._apply(self.sara)
        self.Swipe.do_swipe(self.job, self.sara, 'right', self.emp_user)
        app.jabjob_withdraw()
        app.jabjob_reapply()
        self.assertEqual(app.jabjob_status, 'sent')
        self.assertIn(self.sara, [r[0] for r in self.Swipe.deck(self.job)[1]])

    def test_turning_down_frees_the_interview(self):
        for step in ('reject', 'withdraw', 'hire'):
            app = self._apply(self.sara if step == 'reject' else self.omar)
            if step != 'hire':
                app.jabjob_shortlist()
            elif app.jabjob_status == 'withdrawn':
                app.jabjob_reapply()
                app.jabjob_shortlist()
            app.jabjob_invite_round2()
            slot = self._slot()
            app.jabjob_book_slot(slot)
            event = slot.event_id
            {'reject': app.jabjob_reject, 'withdraw': app.jabjob_withdraw,
             'hire': lambda a=app: a.jabjob_decide(True)}[step]()
            self.assertFalse(slot.applicant_id, step)
            self.assertFalse(event.exists(), step)

    def test_deadline_reminder_then_word_to_the_employer(self):
        app = self._apply(self.sara)
        app.jabjob_shortlist()
        app.jabjob_send_questions(hours=72)
        cron = self.env['hr.applicant']._cron_followups
        cron()
        self.assertFalse(self._sent(app, 'questions_reminder'))
        app.questions_deadline = future(20)
        app.questions_sent_date = future(-52)
        cron()
        cron()
        self.assertEqual(len(self._sent(app, 'questions_reminder')), 1)
        app.questions_deadline = fields.Datetime.now() - timedelta(minutes=10)
        self.assertTrue(app.jabjob_can_answer(), 'answers on their way are still accepted for a while')
        app.questions_deadline = fields.Datetime.now() - timedelta(hours=2)
        self.assertFalse(app.jabjob_can_answer())
        self.assertTrue(app.to_api_candidate()['questions_expired'])
        cron()
        cron()
        self.assertEqual(len(self._told('no_answers')), 1)
        app.jabjob_send_questions(hours=24)
        self.assertTrue(app.jabjob_can_answer())
        self.assertIn('more time', self._sent(app, 'questions')[0].body)

    def test_full_team_closes_the_job_and_nobody_is_left_waiting(self):
        sara, omar = self._apply(self.sara), self._apply(self.omar)
        (sara | omar).jabjob_shortlist()
        sara.jabjob_decide(True)
        self.assertEqual(self.job.jabjob_state, 'closed')
        self.assertTrue(self._told('job_filled'))
        self.assertEqual(omar.jabjob_status, 'shortlisted', 'nobody is turned down automatically')
        self.assertEqual(self.job.jabjob_still_waiting(), omar)
        # more people needed: opening again makes room for one more
        self.job.close_date = fields.Date.today() - timedelta(days=1)
        self.job.action_jabjob_publish()
        self.assertEqual((self.job.jabjob_state, self.job.headcount, self.job.close_date), ('published', 2, False))

    def test_closed_job_can_still_be_reviewed(self):
        app = self._apply(self.omar)
        self.job.action_jabjob_close()
        self.assertEqual([r[0] for r in self.Swipe.deck(self.job)[1]], [self.omar])
        self.Swipe.do_swipe(self.job, self.omar, 'right', self.emp_user)
        self.assertEqual(app.jabjob_status, 'shortlisted')
        with self.assertRaises(UserError):
            self.Swipe.do_swipe(self.job, self.sara, 'right', self.emp_user)

    def test_interview_times_run_out(self):
        sara, omar = self._apply(self.sara), self._apply(self.omar)
        (sara | omar).jabjob_shortlist()
        (sara | omar).jabjob_invite_round2()
        past = self._slot(-1)
        with self.assertRaises(UserError):
            sara.jabjob_book_slot(past)
        sara.jabjob_book_slot(self._slot())
        self.assertTrue(self._told('slots_needed'))
        self.assertEqual(self.job.jabjob_waiting_for_times(), omar)

    def test_confidential_company_stays_hidden_until_the_interview(self):
        self.job.confidential = True
        app = self._apply(self.sara)
        app.jabjob_shortlist()
        app.jabjob_send_questions()
        self.assertNotIn(self.org.name, str(app.to_api_candidate()))
        for msg in self.env['jabjob.notification'].search([('applicant_id', '=', app.id)]):
            self.assertNotIn(self.org.name, msg.body)
        app.jabjob_invite_round2()
        self.assertEqual(app.to_api_candidate()['job']['employer'], self.org.name)
