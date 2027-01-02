"""The contact paywall: a candidate's phone and email never leave the server before the employer has
brought them to round 2, for any endpoint, and then only to that employer."""
import os
from unittest.mock import patch

from odoo.tests import tagged

from ..models.billing import PlanLimit
from .common import future, make_candidate
from .qa_world import OWNER_A, OWNER_B, PHONE_A, VIEWER_A, QaWorld
from .test_qa_access import API

SECRETS = (PHONE_A, PHONE_A[1:], '0' + PHONE_A[3:], 'cand.a@example.test')


@tagged('post_install', '-at_install', 'jabjob', 'jabjob_qa')
class TestQaPaywall(QaWorld):

    def setUp(self):
        super().setUp()
        p = patch.dict(os.environ, {'JABJOB_BILLING': '1'})
        p.start()
        self.addCleanup(p.stop)

    # every address an employer can read, with real ids
    def reads(self, job, app=None):
        out = []
        for rule in self.env['ir.http'].routing_map().iter_rules():
            path = rule.rule[len(API):]
            if not rule.rule.startswith(API) or 'GET' not in (rule.endpoint.routing.get('methods') or ['GET']):
                continue
            if path.startswith('/candidate') or 'export' in path and 'job_id' not in path:
                continue
            for name, rec in (('job_id', job), ('app_id', app or self.app), ('video_id', self.vesume),
                              ('slot_id', self.slot), ('item_id', self.item), ('photo_id', self.photo),
                              ('partner_id', self.cand_a.partner_id)):
                path = path.replace(f'<int:{name}>', str(rec.id))
            path = path.replace('<string:token>', job.share_token).replace(
                '<string:slug>', self.cand_a.public_slug or 'x')
            if '<' not in path:
                out.append(path)
        self.assertGreater(len(out), 45)
        return out

    def leaks(self, job):
        found = [p for p in self.reads(job) if any(s in self.raw(p).text for s in SECRETS)]
        for path, data in ((f'/employer/jobs/{job.id}/deck', {}),):
            if any(s in self.raw(path, data).text for s in SECRETS):
                found.append(path)
        return found

    def test_no_contact_before_round2(self):
        """New, shortlisted, answering and answered: nothing in any response, for the whole team."""
        self.cand_a.skill_card_public = True
        for phone in (OWNER_A, VIEWER_A):
            self.login(phone)
            self.assertFalse(self.leaks(self.job), 'new')
        self.login(OWNER_A)
        self.call(f'/employer/jobs/{self.job.id}/swipe', {'candidate_id': self.cand_a.id, 'direction': 'right'})
        self.assertFalse(self.leaks(self.job), 'shortlisted')
        out = self.raw(f'/employer/jobs/{self.job.id}/questions/send', {'applicant_ids': [self.app.id]})
        self.assertFalse([s for s in SECRETS if s in out.text])
        self.assertFalse(self.leaks(self.job), 'questions')
        self.env.invalidate_all()
        self.app.write({'stage_id': self.app._jj_stage('answered').id})
        self.reply.write({'state': 'uploaded', 'sent_date': future(-1)})
        self.assertFalse(self.leaks(self.job), 'answered')

    def test_contact_only_for_the_company_that_unlocked(self):
        self.login(OWNER_A)
        path = f'/employer/applicants/{self.app.id}/move'
        self.call(path, {'to': 'round2'}, 400)  # no jump from "new" to contact details
        self.call(path, {'to': 'shortlisted'})
        self.call(path, {'to': 'round2'})
        row = self.call(f'/employer/jobs/{self.job.id}/applicants')['applicants'][0]
        self.assertEqual(row['contact']['phone'], PHONE_A)
        self.assertNotIn('cand.a@example.test', str(row))
        # B has the same person in its own pipeline, one step earlier
        env = self.env
        env['jabjob.swipe'].do_swipe(self.job_b, self.cand_a, 'right', self.owner_b)
        self.login(OWNER_B)
        self.assertFalse(self.leaks(self.job_b))
        self.assertFalse(self.leaks(self.job))
        # turned down again: the contact goes away
        self.login(OWNER_A)
        self.call(path, {'to': 'not_selected'})
        self.assertFalse(self.leaks(self.job), 'rejected')

    def test_withdrawn_after_booking(self):
        """A candidate who pulls out takes the phone number along, also from the calendar."""
        self.app.jabjob_shortlist()
        self.app.jabjob_invite_round2()
        self.app.jabjob_book_slot(self.slot)
        self.login(OWNER_A)
        self.assertIn(PHONE_A, self.raw('/employer/calendar').text)
        self.app.jabjob_withdraw()
        self.assertFalse(self.leaks(self.job))

    def test_notifications_to_the_employer(self):
        """Inbox, push and message log of the company never carry the candidate's number."""
        self.app.jabjob_shortlist()
        self.env['jabjob.message'].post(self.app, 'candidate', self.user_a, 'Hello')
        self.app.jabjob_withdraw()
        team = (self.owner_a | self.viewer_a)
        rows = self.env['jabjob.inbox'].search([('user_id', 'in', team.ids)])
        self.assertTrue(rows)
        texts = ' '.join((r.title or '') + (r.body or '') for r in rows) + ' '.join(
            self.env['jabjob.notification'].search([('partner_id', 'in', team.partner_id.ids)]).mapped('body'))
        self.assertFalse([s for s in SECRETS if s in texts])

    # -- charging ------------------------------------------------------------------------
    def unlocks(self):
        return self.env['jabjob.subscription'].usage(self.org_a)['unlocks']

    def test_unlock_charges_once(self):
        self.login(OWNER_A)
        path = f'/employer/jobs/{self.job.id}/swipe'
        for _i in range(3):
            self.call(path, {'candidate_id': self.cand_b.id, 'direction': 'right'})
        self.assertEqual(self.unlocks(), 1)
        self.assertEqual(self.env['hr.applicant'].search_count(
            [('job_id', '=', self.job.id), ('jabjob_candidate_id', '=', self.cand_b.id)]), 1)

    def test_own_applicants_are_free_and_failed_swipe_costs_nothing(self):
        self.login(OWNER_A)
        self.call(f'/employer/jobs/{self.job.id}/swipe', {'candidate_id': self.cand_a.id, 'direction': 'right'})
        self.call(f'/employer/jobs/{self.job.id}/swipe', {'candidate_id': self.cand_b.id, 'direction': 'up'}, 400)
        self.call(f'/employer/jobs/{self.job.id}/swipe', {'candidate_id': 99999999, 'direction': 'right'}, 404)
        self.job.action_jabjob_close()
        self.call(f'/employer/jobs/{self.job.id}/swipe', {'candidate_id': self.cand_b.id, 'direction': 'right'}, 400)
        self.assertEqual(self.unlocks(), 0)

    def test_limit_is_enforced(self):
        plan = self.env['jabjob.subscription'].plan_of(self.org_a)
        self.login(OWNER_A)
        for i in range(plan.unlocks_per_month + 1):
            _u, cand = make_candidate(self.env, f'+2010222200{i:02d}', f'P{i}')
            res = self.raw(f'/employer/jobs/{self.job.id}/swipe', {'candidate_id': cand.id, 'direction': 'right'})
            self.assertEqual(res.status_code, 200 if i < plan.unlocks_per_month else 402, res.text[:200])
        self.assertEqual(self.unlocks(), plan.unlocks_per_month)

    def test_undo_gives_the_unlock_back_once(self):
        self.env['jabjob.swipe'].do_swipe(self.job, self.cand_b, 'right', self.owner_a)
        self.login(OWNER_A)
        self.call(f'/employer/jobs/{self.job.id}/undo', {})
        self.call(f'/employer/jobs/{self.job.id}/undo', {}, 400)
        self.assertEqual(self.unlocks(), 0)

    def test_qa_21_double_tap_is_one_decision(self):
        """QA-21: after a double tap one Undo takes the decision back."""
        self.login(OWNER_A)
        for direction in ('right', 'left'):
            for _i in range(3):
                self.call(f'/employer/jobs/{self.job.id}/swipe', {'candidate_id': self.cand_b.id, 'direction': direction})
            self.call(f'/employer/jobs/{self.job.id}/undo', {})
            self.call(f'/employer/jobs/{self.job.id}/undo', {}, 400)

    def test_qa_16_contact_seen_then_undo(self):
        """QA-16: once the phone number was shown, the unlock cannot be undone for a free one."""
        self.login(OWNER_A)
        self.call(f'/employer/jobs/{self.job.id}/swipe', {'candidate_id': self.cand_b.id, 'direction': 'right'})
        self.env.invalidate_all()
        app = self.env['hr.applicant'].search([('jabjob_candidate_id', '=', self.cand_b.id)])
        for to in ('round2', 'not_selected', 'shortlisted'):
            self.call(f'/employer/applicants/{app.id}/move', {'to': to})
        self.call(f'/employer/jobs/{self.job.id}/undo', {}, 400)
        self.env.invalidate_all()
        self.assertEqual(self.unlocks(), 1)

    def test_qa_05_bonus_unlocks_are_returned_and_counted_once(self):
        """QA-05: an undone swipe returns the extra shortlist it used, and a shortlist paid with an
        extra one does not use up the plan as well."""
        Swipe, org = self.env['jabjob.swipe'], self.org_a
        plan = self.env['jabjob.subscription'].plan_of(org)
        plan.unlocks_per_month = 1
        org.jabjob_bonus_unlocks = 2
        people = [make_candidate(self.env, f'+2010333300{i:02d}', f'P{i}')[1] for i in range(4)]
        Swipe.do_swipe(self.job, people[0], 'right', self.owner_a)
        Swipe.do_swipe(self.job, people[1], 'right', self.owner_a)
        self.assertEqual(org.jabjob_bonus_unlocks, 1)
        Swipe.undo_last(self.job, self.owner_a)
        self.assertEqual(org.jabjob_bonus_unlocks, 2, 'undo returns the extra shortlist')
        Swipe.do_swipe(self.job, people[1], 'right', self.owner_a)
        self.assertEqual(self.unlocks(), 1, 'paid with an extra one, not with the plan')
        Swipe.do_swipe(self.job, people[2], 'right', self.owner_a)
        self.assertEqual(org.jabjob_bonus_unlocks, 0)
        with self.assertRaises(PlanLimit):
            Swipe.do_swipe(self.job, people[3], 'right', self.owner_a)
        self.assertEqual(org.jabjob_bonus_unlocks, 0, 'never negative')

    def test_qa_15_talent_limit_says_plan_limit(self):
        """QA-15: reaching the limit in talent search opens the plans screen, like on the deck."""
        self.env['jabjob.subscription'].plan_of(self.org_a).unlocks_per_month = 0
        self.login(OWNER_A)
        out = self.call('/employer/talent/swipe', {'candidate_id': self.cand_b.id, 'direction': 'right',
                                                   'job_id': self.job.id}, 402)
        self.assertEqual(out['error']['code'], 'plan_limit')
        self.assertFalse(self.env['jabjob.talent.mark'].search([('org_id', '=', self.org_a.id)]))
