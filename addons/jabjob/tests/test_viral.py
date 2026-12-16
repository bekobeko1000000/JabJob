import json
import os
import subprocess
import tempfile
import unittest
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.tests import HttpCase, TransactionCase, tagged

from ..models.billing import PlanLimit
from ..services import media
from .common import make_candidate, make_employer
from .test_fullapp import _published_job


def _publish_vesume(env, cand, data=b'fake-webm-bytes'):
    video = env['jabjob.video'].create({'candidate_id': cand.id, 'kind': 'vesume', 'storage_backend': 'local',
                                        'role_id': cand.role_ids[:1].id})
    video.store_local(data, 'video/webm')
    video.mark_uploaded(duration=40)
    video.action_publish()
    return video


@tagged('post_install', '-at_install', 'jabjob')
class TestReferralRewards(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Reward = self.env['jabjob.referral.reward']

    def test_candidate_brings_candidate(self):
        ref_user, referrer = make_candidate(self.env, '+201001110001', 'Mona Referrer')
        _u, friend = make_candidate(self.env, '+201001110002', 'Omar Friend', publish=False)
        friend.partner_id.jabjob_referred_by_id = referrer.partner_id
        self.assertFalse(referrer.featured_until)
        self.assertFalse(self.Reward.search([('referrer_id', '=', referrer.partner_id.id)]),
                         'signing up alone earns nothing')
        _publish_vesume(self.env, friend)
        reward = self.Reward.search([('referrer_id', '=', referrer.partner_id.id)])
        self.assertEqual((reward.kind, reward.amount, reward.state), ('featured_days', 7, 'granted'))
        self.assertTrue(referrer.jabjob_is_featured())
        until = referrer.featured_until
        # a second Vesume of the same friend does not pay twice
        _publish_vesume(self.env, friend)
        self.assertEqual(len(self.Reward.search([('referrer_id', '=', referrer.partner_id.id)])), 1)
        self.assertEqual(referrer.featured_until, until)
        note = self.env['jabjob.inbox'].search([('user_id', '=', ref_user.id), ('kind', '=', 'referral')])
        self.assertIn('Omar', note.body)
        summary = self.Reward.summary_for(referrer.partner_id)
        self.assertEqual(summary['featured_days'], 7)

    def test_featured_days_stack(self):
        _u, referrer = make_candidate(self.env, '+201001110011', 'Stacker')
        later = fields.Datetime.now() + timedelta(days=10)
        referrer.featured_until = later
        _u2, friend = make_candidate(self.env, '+201001110012', 'Friend Two', publish=False)
        friend.partner_id.jabjob_referred_by_id = referrer.partner_id
        _publish_vesume(self.env, friend)
        self.assertEqual(referrer.featured_until, later + timedelta(days=7))

    def test_employer_brings_employer_and_bonus_unlocks(self):
        ref_user, ref_org = make_employer(self.env, '+201001110021', 'Referrer HR', 'Nile Hotel')
        friend_user, friend_org = make_employer(self.env, '+201001110022', 'Friend HR', 'Delta Calls')
        friend_user.partner_id.jabjob_referred_by_id = ref_user.partner_id
        job = _published_job(self.env, friend_user, friend_org)
        self.assertEqual(ref_org.jabjob_bonus_unlocks, 10)
        self.assertEqual(friend_org.jabjob_bonus_unlocks, 5, 'two-sided: the new company gets a welcome')
        # a second job pays nothing more
        _published_job(self.env, friend_user, friend_org)
        self.assertEqual(ref_org.jabjob_bonus_unlocks, 10)
        # extra shortlists are used only once the plan's own are used up
        Sub = self.env['jabjob.subscription']
        with patch.dict(os.environ, {'JABJOB_BILLING': '1'}), \
                patch.object(type(Sub), 'usage', lambda s, e: {'jobs': 0, 'unlocks': 999}):
            Sub.check_quota(friend_org, 'unlock')
            self.assertEqual(friend_org.jabjob_bonus_unlocks, 4)
            friend_org.jabjob_bonus_unlocks = 0
            with self.assertRaises(PlanLimit):
                Sub.check_quota(friend_org, 'unlock')
        self.assertTrue(job)

    def test_colleague_is_not_a_referral(self):
        ref_user, org = make_employer(self.env, '+201001110031', 'Owner', 'Same Co')
        colleague = self.env['res.partner'].create({'name': 'Colleague', 'parent_id': org.id,
                                                    'jabjob_role': 'employer',
                                                    'jabjob_referred_by_id': ref_user.partner_id.id})
        self.assertTrue(colleague)
        _published_job(self.env, ref_user, org)
        self.assertEqual(org.jabjob_bonus_unlocks, 0)

    def test_first_payment_gives_free_month(self):
        ref_user, ref_org = make_employer(self.env, '+201001110041', 'Referrer', 'Pyramid Retail')
        friend_user, friend_org = make_employer(self.env, '+201001110042', 'Friend', 'Sphinx Cafe')
        friend_user.partner_id.jabjob_referred_by_id = ref_user.partner_id
        growth = self.env.ref('jabjob.plan_growth', raise_if_not_found=False) or \
            self.env['jabjob.plan'].search([('code', '=', 'growth')])
        pay = self.env['jabjob.payment'].create({'employer_id': friend_org.id, 'user_id': friend_user.id,
                                                 'plan_id': growth.id, 'months': 1, 'amount': 7000,
                                                 'currency': 'EGP'})
        self.env['jabjob.payment'].handle_callback({
            'id': 111, 'success': True, 'pending': False, 'amount_cents': 700000,
            'order': {'id': 9, 'merchant_order_id': pay.reference}})
        self.assertEqual(pay.state, 'paid')
        sub = self.env['jabjob.subscription'].current(ref_org)
        self.assertEqual(sub.plan_id.code, 'basic', 'a referrer on Free gets a month of Basic')
        self.assertIn('Referral reward', sub.note)
        # a renewal is not a first payment
        pay2 = self.env['jabjob.payment'].create({'employer_id': friend_org.id, 'user_id': friend_user.id,
                                                  'plan_id': growth.id, 'months': 1, 'amount': 7000,
                                                  'currency': 'EGP'})
        self.env['jabjob.payment'].handle_callback({
            'id': 112, 'success': True, 'pending': False, 'amount_cents': 700000,
            'order': {'id': 10, 'merchant_order_id': pay2.reference}})
        self.assertEqual(self.Reward.search_count([('referrer_id', '=', ref_user.partner_id.id),
                                                   ('kind', '=', 'free_month')]), 1)

    def test_monthly_cap(self):
        _u, referrer = make_candidate(self.env, '+201001110051', 'Capped')
        with patch.dict(os.environ, {'JABJOB_REF_MONTHLY_CAP': '1'}):
            for i in range(2):
                _u2, friend = make_candidate(self.env, f'+20100111006{i}', f'Friend {i}', publish=False)
                friend.partner_id.jabjob_referred_by_id = referrer.partner_id
                _publish_vesume(self.env, friend)
        rewards = self.Reward.search([('referrer_id', '=', referrer.partner_id.id)], order='id')
        self.assertEqual(rewards.mapped('state'), ['granted', 'capped'])


@tagged('post_install', '-at_install', 'jabjob')
class TestShareVideo(TransactionCase):

    def _sample(self):
        path = os.path.join(tempfile.mkdtemp(), 'in.webm')
        subprocess.run(
            ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=size=640x360:rate=25:duration=2',
             '-f', 'lavfi', '-i', 'sine=frequency=440:duration=2', '-c:v', 'libvpx', '-c:a', 'libopus', path],
            check=True, capture_output=True, timeout=120)
        with open(path, 'rb') as f:
            return f.read()

    def test_vertical_mp4_with_end_card(self):
        if not media.available():
            raise unittest.SkipTest('ffmpeg not installed')
        _u, cand = make_candidate(self.env, '+201001110071', 'Share Test', publish=False)
        video = _publish_vesume(self.env, cand, self._sample())
        with self.assertRaises(Exception):
            draft = self.env['jabjob.video'].create({'candidate_id': cand.id, 'kind': 'vesume',
                                                     'storage_backend': 'local'})
            draft.request_share_video('https://app.example/card/x')
        video.request_share_video('https://app.example/card/abc?ref=r1', 'ar')
        self.assertEqual(video.share_state, 'pending')
        self.env['jabjob.video']._cron_make_share_videos()
        self.assertEqual(video.share_state, 'pending', 'waits until the recording is compressed')
        self.env['jabjob.video']._cron_process_videos()
        self.env['jabjob.video']._cron_make_share_videos()
        self.assertEqual(video.share_state, 'done')
        self.assertEqual(video.share_download_url(), f'/api/jabjob/videos/{video.id}/share.mp4')
        path = os.path.join(tempfile.mkdtemp(), 's.mp4')
        with open(path, 'wb') as f:
            f.write(video.share_attachment_id.raw)
        out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                              'stream=width,height,codec_name', '-of', 'csv=p=0', path],
                             capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, 'h264,720,1280')
        # recording (2 s, untouched) + 3 s end card
        self.assertAlmostEqual(media.probe_duration(path), 5, delta=0.5)
        # same link and language again: nothing to redo
        video.request_share_video('https://app.example/card/abc?ref=r1', 'ar')
        self.assertEqual(video.share_state, 'done')
        att = video.share_attachment_id
        video.action_delete()
        self.assertFalse(att.exists())
        self.assertFalse(video.share_state)


@tagged('post_install', '-at_install', 'jabjob')
class TestViralApi(HttpCase):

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

    def login(self, phone):
        _s, out = self.call('/auth/otp/request', {'phone': phone})
        status, out = self.call('/auth/otp/verify', {'phone': phone, 'code': out['debug_code']})
        self.assertEqual(status, 200, out)

    def test_share_and_hired_card_and_referral(self):
        emp_user, org = make_employer(self.env, '+201001110081', 'HR', 'Cairo Calls')
        _u, cand = make_candidate(self.env, '+201001110082', 'Nour Hassan')
        other_user, other = make_candidate(self.env, '+201001110083', 'Someone Else')
        video = cand.best_vesume_id
        job = _published_job(self.env, emp_user, org)
        app = self.env['jabjob.candidate'].create_application(cand, job)

        self.login('+201001110082')
        status, out = self.call(f'/candidate/videos/{video.id}/share-video', {'lang': 'en'})
        self.assertEqual(status, 200, out)
        self.assertEqual(out['share']['state'], 'pending')
        self.assertIn(f'/card/{cand.public_slug}?ref=', out['share']['link'])
        self.assertIn(cand.partner_id.jabjob_ref_code, out['share']['link'])
        status, out = self.call(f'/candidate/videos/{other.best_vesume_id.id}/share-video')
        self.assertEqual(status, 404, 'only your own Vesume')

        status, out = self.call(f'/candidate/applications/{app.id}/hired-card')
        self.assertEqual(status, 400, 'only once hired')
        app.jabjob_decide(True)
        status, out = self.call(f'/candidate/applications/{app.id}/hired-card')
        self.assertEqual(status, 200, out)
        self.assertEqual(out['card']['employer'], 'Cairo Calls')
        self.assertEqual(out['card']['first_name'], 'Nour')
        self.assertIn('?ref=', out['card']['link'])
        job.confidential = True
        status, out = self.call(f'/candidate/applications/{app.id}/hired-card')
        self.assertIsNone(out['card']['employer'], 'confidential employers stay hidden')

        status, out = self.call('/referral')
        self.assertEqual(out['rewards']['cand_vesume_days'], 7)
        self.assertEqual(out['earned']['featured_days'], 0)
