"""The full-app features: team, inbox, chat, candidate extras, growth, talent search."""
import json
import os
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import HttpCase, TransactionCase, tagged

from .common import chat_job, future, make_candidate, make_employer


def _published_job(env, user, org):
    job, _ = chat_job(env, user, org, [
        'I need 2 receptionists in Dubai Marina, fluent English, full time, 9000 to 11000 AED a month'])
    job.action_jabjob_publish()
    return job


@tagged('post_install', '-at_install', 'jabjob')
class TestFullAppModels(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.emp_user, cls.org = make_employer(env, '+971500100001')
        cls.sara_user, cls.sara = make_candidate(env, '+971500100010', 'Sara')
        cls.lina_user, cls.lina = make_candidate(env, '+971500100012', 'Lina', area='jabjob.area_jlt')
        cls.job = _published_job(env, cls.emp_user, cls.org)

    def test_team_invite_and_roles(self):
        self.assertEqual(self.emp_user.partner_id.jabjob_team_role, 'owner')
        self.env['jabjob.team.invite'].invite(self.org, '+971500100099', 'Ali', 'viewer', self.emp_user,
                                              'https://app.example')
        # The invited phone signs up as employer without a company name and joins the team
        user = self.env['res.users'].jabjob_signup('+971500100099', 'employer', 'Ali')
        self.assertEqual(user.partner_id.commercial_partner_id, self.org)
        self.assertEqual(user.partner_id.jabjob_team_role, 'viewer')
        self.assertIn(user.partner_id, self.org.jabjob_team())
        self.assertEqual(self.env['jabjob.team.invite'].search([('phone', '=', '+971500100099')]).state, 'accepted')
        with self.assertRaises(UserError):
            self.env['jabjob.team.invite'].invite(self.org, '+971500100099', '', 'recruiter', self.emp_user, 'x')

    def test_inbox_and_new_applicant(self):
        app = self.env['jabjob.candidate'].create_application(self.sara, self.job)
        Inbox = self.env['jabjob.inbox']
        self.assertTrue(Inbox.search([('user_id', '=', self.emp_user.id), ('kind', '=', 'new_applicant')]))
        self.env['jabjob.swipe'].do_swipe(self.job, self.sara, 'right', self.emp_user)
        self.assertEqual(app.jabjob_status, 'shortlisted')
        item = Inbox.search([('user_id', '=', self.sara_user.id), ('kind', '=', 'shortlisted')], limit=1)
        self.assertEqual(item.link, f'/me/applications/{app.id}')
        self.assertEqual(Inbox.unread_count(self.sara_user), len(Inbox.search([('user_id', '=', self.sara_user.id)])))

    def test_chat_only_after_shortlist(self):
        Msg = self.env['jabjob.message']
        app = self.env['jabjob.candidate'].create_application(self.sara, self.job)
        self.assertFalse(Msg.can_chat(app))
        self.env['jabjob.swipe'].do_swipe(self.job, self.sara, 'right', self.emp_user)
        self.assertTrue(Msg.can_chat(app))
        Msg.post(app, 'employer', self.emp_user, 'Hi Sara, are you free on Monday?')
        self.assertEqual(Msg.unread_for(self.sara_user, 'candidate'), 1)

    def test_block_and_report_chat(self):
        Msg = self.env['jabjob.message']
        app = self.env['jabjob.candidate'].create_application(self.sara, self.job)
        self.env['jabjob.swipe'].do_swipe(self.job, self.sara, 'right', self.emp_user)
        Msg.set_blocked(app, 'candidate', True)
        self.assertFalse(Msg.can_chat(app))
        with self.assertRaises(UserError):
            Msg.post(app, 'employer', self.emp_user, 'Hello?')
        with self.assertRaises(UserError):
            Msg.set_blocked(app, 'employer', False)  # only the blocker can unblock
        Msg.set_blocked(app, 'candidate', False)
        self.assertTrue(Msg.can_chat(app))
        rep = self.env['jabjob.report'].file('offensive', user=self.sara_user, applicant=app,
                                             accused=self.emp_user, note='rude messages')
        self.assertEqual(rep.target_state, 'open')
        Msg.set_blocked(app, 'candidate', True)
        self.assertEqual(rep.target_state, 'blocked')
        rep.action_block_account()
        self.assertFalse(self.emp_user.active)
        self.assertEqual(rep.state, 'hidden')

    def test_screening_deadline_and_timeline(self):
        app = self.env['jabjob.candidate'].create_application(self.sara, self.job)
        self.env['jabjob.swipe'].do_swipe(self.job, self.sara, 'right', self.emp_user)
        app.jabjob_send_questions(hours=2)
        delta = app.questions_deadline - app.questions_sent_date
        self.assertEqual(delta, timedelta(hours=2))
        steps = {s['key']: s for s in app._jj_timeline()}
        self.assertEqual(steps['questions']['state'], 'done')
        self.assertEqual(steps['answers']['state'], 'current')
        self.assertEqual(steps['answers']['hint'], 'questions')

    def test_saved_jobs_alerts_completeness(self):
        self.env['jabjob.saved.job'].create({'candidate_id': self.sara.id, 'job_id': self.job.id})
        self.assertIn(self.job, self.sara.saved_job_ids.job_id)
        score = self.sara.completeness()
        self.assertTrue(0 < score['score'] < 100)
        self.assertIn('photo', score['missing'])
        self.sara.headline = 'Hotel receptionist, 3 years'
        self.assertNotIn('headline', self.sara.completeness()['missing'])

    def test_reviews_need_interview_and_three_to_show(self):
        Review = self.env['jabjob.employer.review']
        app = self.env['jabjob.candidate'].create_application(self.sara, self.job)
        with self.assertRaises(UserError):
            Review.submit(app, 5, 'Great')
        app.jabjob_decide(True)
        Review.submit(app, 5, 'Great')
        self.assertIsNone(self.org.jabjob_rating_summary(), 'hidden below three reviews')
        for i, cand in enumerate([self.lina, make_candidate(self.env, '+971500100013', 'Hala')[1]]):
            a = self.env['jabjob.candidate'].create_application(cand, self.job)
            a.jabjob_decide(True)
            Review.submit(a, 3 + i, '')
        self.assertEqual(self.org.jabjob_rating_summary(), {'average': 4.0, 'count': 3})

    def test_job_invite_once(self):
        Invite = self.env['jabjob.job.invite']
        Invite.invite(self.job, self.lina, self.emp_user, 'https://app.example')
        msg = self.env['jabjob.notification'].search([('kind', '=', 'invite')], limit=1)
        self.assertIn(f'/j/{self.job.share_token}', msg.body)
        with self.assertRaises(UserError):
            Invite.invite(self.job, self.lina, self.emp_user, 'https://app.example')

    def test_featured_first_and_talent_marks(self):
        Mark = self.env['jabjob.talent.mark']
        self.lina.featured_until = fields.Datetime.now() + timedelta(days=3)
        _total, cands = Mark.search_pool(self.org)
        self.assertEqual(cands[0], self.lina)
        _t, rows = self.env['jabjob.swipe'].deck(self.job)
        self.assertEqual(rows[0][0], self.lina, 'featured first when nobody applied')
        Mark.create({'org_id': self.org.id, 'candidate_id': self.lina.id, 'kind': 'skipped'})
        _total, cands = Mark.search_pool(self.org)
        self.assertNotIn(self.lina, cands)
        role = self.env.ref('jabjob.role_waiter')
        _total, cands = Mark.search_pool(self.org, role_id=role.id)
        self.assertFalse(cands)

    def test_broadcast_and_verify(self):
        b = self.env['jabjob.broadcast'].create({'name': 'New jobs', 'audience': 'candidates', 'marketing': False,
                                                 'body_en': 'Hotels are hiring this week', 'link': '/jobs'})
        b.action_send()
        self.assertEqual(b.state, 'done')
        self.assertGreaterEqual(b.sent_count, 2)
        self.assertTrue(self.env['jabjob.inbox'].search([('user_id', '=', self.sara_user.id), ('kind', '=', 'broadcast')]))
        self.assertFalse(self.env['jabjob.inbox'].search([('user_id', '=', self.emp_user.id), ('kind', '=', 'broadcast')]))
        self.org.action_jabjob_verify()
        self.assertTrue(self.org.jabjob_verified)
        self.assertTrue(self.env['jabjob.notification'].search([('kind', '=', 'verified'),
                                                                ('partner_id', '=', self.emp_user.partner_id.id)]))


@tagged('post_install', '-at_install', 'jabjob')
class TestFullAppApi(HttpCase):

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param('jabjob.otp_debug', 'True')
        env_patch = patch.dict(os.environ, {'JABJOB_STORAGE': 'local'})
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def call(self, path, data=None, method=None):
        method = method or ('POST' if data is not None else 'GET')
        headers = {'Content-Type': 'application/json', 'X-JabJob': '1'}
        res = self.url_open('/api/jabjob' + path, data=json.dumps(data) if data is not None else None,
                            headers=headers, method=method)
        return res.status_code, res.json()

    def login(self, phone, **signup):
        _s, out = self.call('/auth/otp/request', {'phone': phone})
        code = out['debug_code']
        status, out = self.call('/auth/otp/verify', {'phone': phone, 'code': code, **signup})
        self.assertEqual(status, 200, out)
        return out

    def test_employer_screens_and_roles(self):
        emp_user, org = make_employer(self.env, '+971500200001')
        _u, sara = make_candidate(self.env, '+971500200010', 'Sara')
        job = _published_job(self.env, emp_user, org)
        app = self.env['jabjob.candidate'].create_application(sara, job)

        self.login('+971500200001')
        status, dash = self.call('/employer/dashboard')
        self.assertEqual(status, 200, dash)
        self.assertEqual(dash['stats']['open_jobs'], 1)
        self.assertEqual(dash['stats']['to_review'], 1)
        status, board = self.call(f'/employer/jobs/{job.id}/pipeline')
        self.assertEqual([c['id'] for c in board['columns'][0]['cards']], [app.id])
        status, out = self.call(f'/employer/applicants/{app.id}/move', {'to': 'hired'})
        self.assertEqual(status, 400, 'new applicants go to Shortlisted first')
        status, out = self.call(f'/employer/applicants/{app.id}/move', {'to': 'shortlisted'})
        self.assertEqual(out['card']['status'], 'shortlisted')
        status, out = self.call(f'/employer/applicants/{app.id}/move', {'to': 'answer_questions', 'hours': 2})
        self.assertEqual(out['card']['status'], 'answer_questions')

        status, comp = self.call('/employer/company', {'about': 'We run hotels.', 'industry': 'Hotels'})
        self.assertEqual(status, 200, comp)
        status, pub = self.call(f'/public/company/{comp["slug"]}')
        self.assertEqual(pub['about'], 'We run hotels.')
        self.assertEqual(len(pub['jobs']), 1)

        status, team = self.call('/employer/team/invite', {'phone': '+971500200099', 'role': 'viewer'})
        self.assertEqual(status, 200, team)
        self.assertEqual(len(team['invites']), 1)

        # The viewer joins and can look but not change anything
        self.call('/auth/logout', {})
        me = self.login('+971500200099', role='employer', name='Viewer')
        self.assertEqual(me['user']['company']['id'], org.id)
        self.assertEqual(me['user']['team_role'], 'viewer')
        status, _ = self.call(f'/employer/jobs/{job.id}/pipeline')
        self.assertEqual(status, 200)
        status, out = self.call(f'/employer/applicants/{app.id}/move', {'to': 'not_selected'})
        self.assertEqual((status, out['error']['code']), (403, 'team_role'))
        status, _ = self.call(f'/employer/jobs/{job.id}/deck', {'filters': {}})
        self.assertEqual(status, 200, 'viewers can still look at the deck')

    def test_talent_swipe_sends_questions(self):
        emp_user, org = make_employer(self.env, '+971500300001')
        _u, sara = make_candidate(self.env, '+971500300010', 'Sara')
        job = _published_job(self.env, emp_user, org)
        self.login('+971500300001')
        status, out = self.call('/employer/talent')
        self.assertIn(sara.id, [c['id'] for c in out['cards']])
        status, out = self.call('/employer/talent/swipe', {'candidate_id': sara.id, 'direction': 'right',
                                                         'job_id': job.id, 'send_questions': True, 'hours': 2})
        self.assertEqual(status, 200, out)
        self.assertTrue(out['questions_sent'])
        app = self.env['hr.applicant'].browse(out['applicant_id'])
        self.assertEqual(app.jabjob_status, 'answer_questions')
        status, out = self.call('/employer/talent')
        self.assertNotIn(sara.id, [c['id'] for c in out['cards']])
        status, saved = self.call('/employer/talent/saved')
        self.assertEqual(saved['cards'][0]['job_id'], job.id)

    def test_referral_signup(self):
        _u, sara = make_candidate(self.env, '+971500400010', 'Sara')
        self.login('+971500400010')
        status, ref = self.call('/referral')
        self.assertIn('?ref=', ref['url'])
        self.call('/auth/logout', {})
        self.login('+971500400011', role='candidate', name='Friend', consent=True, ref=ref['code'])
        friend = self.env['res.users'].search([('login', '=', '+971500400011')])
        self.assertEqual(friend.partner_id.jabjob_referred_by_id, sara.partner_id)
