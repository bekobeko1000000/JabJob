"""The happy path, over HTTP, of the endpoints that no other test calls with success: the full loop
from both sides, then the smaller screens. Cases QA-HAPPY-* in docs/qa."""
import base64
from unittest.mock import patch

from odoo import fields
from odoo.tests import tagged

from .common import future
from .qa_world import OWNER_A, PHONE_A, PHONE_B, QaWorld, png


@tagged('post_install', '-at_install', 'jabjob', 'jabjob_qa')
class TestQaHappy(QaWorld):

    def test_full_loop_from_invitation_to_review(self):
        """Employer invites, worker accepts, answers are skipped, round 2, booking, contact, hired, review."""
        self.login(OWNER_A)
        self.call(f'/employer/jobs/{self.job.id}/invite', {'candidate_id': self.cand_b.id})
        self.login(PHONE_B)
        inv = self.env['jabjob.job.invite'].search([('candidate_id', '=', self.cand_b.id)])
        self.assertTrue(self.env['jabjob.inbox'].search_count([('user_id', '=', self.user_b.id)]), 'worker told')
        self.call(f'/candidate/invites/{inv.id}/answer', {'accept': True})
        app = self.env['hr.applicant'].search([('jabjob_candidate_id', '=', self.cand_b.id), ('job_id', '=', self.job.id)])
        self.assertEqual(len(app), 1)
        self.login(OWNER_A)
        self.assertTrue(self.env['jabjob.inbox'].search_count(
            [('user_id', '=', self.owner_a.id), ('applicant_id', '=', app.id)]), 'employer told')
        if app.jabjob_status == 'sent':
            self.call(f'/employer/jobs/{self.job.id}/swipe', {'candidate_id': self.cand_b.id, 'direction': 'right'})
        self.assertNotIn(PHONE_B, self.raw(f'/employer/applicants/{app.id}').text)
        out = self.call(f'/employer/jobs/{self.job.id}/round2', {'applicant_ids': [app.id]})
        self.assertEqual(out['applicants'][0]['contact']['phone'], PHONE_B)
        self.login(PHONE_B)
        booked = self.call(f'/candidate/applications/{app.id}/book', {'slot_id': self.slot.id})['application']
        self.assertEqual(booked['status'], 'round2')
        self.assertEqual(self.slot.applicant_id, app)
        self.slot.start = future(-2)
        self.login(OWNER_A)
        self.call(f'/employer/applicants/{app.id}/decide', {'hired': True})
        self.assertIn(app.jabjob_status, ('offer', 'hired'))
        self.login(PHONE_B)
        self.call(f'/candidate/applications/{app.id}/review', {'stars': 5, 'comment': 'Kind people'})
        self.assertEqual(self.env['jabjob.employer.review'].search([('applicant_id', '=', app.id)]).stars, 5)

    def test_turn_down_bring_back_and_report_chat(self):
        self.login(OWNER_A)
        self.call(f'/employer/applicants/{self.app.id}/decide', {'hired': False})
        self.assertEqual(self.app.jabjob_status, 'not_selected')
        self.call(f'/employer/applicants/{self.app.id}/bring-back', {})
        self.assertNotEqual(self.app.jabjob_status, 'not_selected')
        self.call(f'/chats/{self.app.id}/report', {'reason': 'fake', 'note': 'test'})
        self.assertTrue(self.env['jabjob.report'].search_count([('applicant_id', '=', self.app.id)]))

    def test_worker_screens(self):
        self.login(PHONE_A)
        self.call(f'/candidate/videos/{self.vesume.id}/main', {})
        self.assertEqual(self.cand_a.main_vesume_id, self.vesume)
        n = len(self.cand_a.portfolio_ids)
        self.call('/candidate/portfolio', {'kind': 'certificate', 'title': 'First aid', 'image': png()})
        self.assertEqual(len(self.cand_a.portfolio_ids), n + 1)
        self.call('/candidate/saved', {'job_token': self.job_b.share_token})
        self.assertEqual([j['id'] for j in self.call('/candidate/saved')['jobs']], [self.job_b.id])
        self.call('/candidate/saved', {'job_token': self.job_b.share_token, 'saved': False})
        self.assertFalse(self.call('/candidate/saved')['jobs'])
        self.call(f'/candidate/videos/{self.vesume.id}/share-video', {'lang': 'en'})
        self.assertEqual(self.call(f'/candidate/videos/{self.vesume.id}/share-video')['share']['state'],
                         self.vesume.share_state or None)
        self.vesume.share_attachment_id = self.env['ir.attachment'].create({'name': 's.mp4', 'raw': b'mp4'})
        self.assertEqual(self.raw(f'/videos/{self.vesume.id}/share.mp4').content, b'mp4')
        self.vesume.thumb_attachment_id = self.env['ir.attachment'].create(
            {'name': 't.png', 'raw': base64.b64decode(png().split(',')[1])})
        self.assertEqual(self.raw(f'/videos/{self.vesume.id}/thumb').status_code, 200)
        self.call('/report', {'job_token': self.job_b.share_token, 'reason': 'fake'})
        self.assertEqual(self.env['jabjob.report'].search([('job_id', '=', self.job_b.id)]).reporter_id, self.user_a)

    def test_employer_screens(self):
        self.login(OWNER_A)
        self.assertGreater(len(self.call('/employer/company/photos', {'image': png()})['photos']), 1)
        made = self.call(f'/employer/jobs/{self.job.id}/video', {'mime_type': 'video/webm'})['video']
        self.env['jabjob.video'].browse(made['id']).store_local(b'v', 'video/webm')
        self.call(f'/employer/jobs/{self.job.id}/video/{made["id"]}/complete', {'duration': 20})
        self.assertEqual(self.job.job_video_id.id, made['id'])
        inv = self.env['jabjob.cv.invite'].create({'job_id': self.job.id, 'name': 'X', 'email': 'x@example.test'})
        self.call(f'/employer/jobs/{self.job.id}/cv/{inv.id}/delete', {})
        self.assertFalse(inv.exists())
        self.call('/employer/talent/swipe', {'candidate_id': self.cand_b.id, 'direction': 'left'})
        self.assertEqual(self.call('/employer/talent/undo', {})['candidate']['id'], self.cand_b.id)
        self.call(f'/employer/jobs/{self.job.id}/swipe', {'candidate_id': self.cand_a.id, 'direction': 'right'})
        itv = self.call(f'/employer/applicants/{self.app.id}/interview', {})['interview']
        self.assertEqual(self.call(f'/employer/interviews/{itv["id"]}')['interview']['id'], itv['id'])
        self.assertTrue(self.call(f'/employer/interviews/{itv["id"]}/ice')['ice_servers'])
        self.call(f'/employer/interviews/{itv["id"]}/send-link', {})

    def test_checkout_and_receipt(self):
        """Paymob itself is replaced: no live gateway in tests."""
        answer = {'id': 'int_1', 'intention_order_id': 77, 'client_secret': 'cs'}
        with patch('odoo.addons.jabjob.services.paymob.create_intention', return_value=answer) as gateway, \
                patch('odoo.addons.jabjob.services.paymob.checkout_url', return_value='https://pay.example/cs'):
            self.login(OWNER_A)
            plan = self.env['jabjob.plan'].search([('price_month', '>', 0), ('contact_sales', '=', False)], limit=1)
            out = self.call('/employer/plan/checkout', {'plan': plan.code, 'months': 1})
            pay = self.env['jabjob.payment'].search([('reference', '=', out['reference'])])
            self.assertEqual(gateway.call_args.args[0], int(round(pay.amount * 100)))
            self.assertEqual(pay.state, 'pending')
            self.login(PHONE_A)
            with patch.dict('os.environ', {'JABJOB_BOOST_PRICE': '99', 'JABJOB_CANDIDATES_FREE': '0'}):
                self.call('/candidate/boost/checkout', {})
        pay.write({'state': 'paid', 'paid_date': fields.Datetime.now()})
        self.owner_a.partner_id.write({'email': 'owner@example.test', 'jabjob_email_verified': True})
        self.login(OWNER_A)
        with patch('odoo.addons.jabjob.services.email.send', return_value=True) as mail:
            self.call(f'/employer/payments/{pay.reference}/email', {})
        self.assertTrue(mail.called)
