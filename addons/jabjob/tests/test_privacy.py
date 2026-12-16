import json
import os
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged

from ..models.privacy import POLICY_VERSION, _add_working_days
from .common import make_candidate, make_employer


@tagged('post_install', '-at_install', 'jabjob')
class TestPrivacy(HttpCase):
    """Egypt PDPL basics: consent records, copy of data, requests, retention."""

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
        status, out = self.call('/auth/otp/request', {'phone': phone})
        code = out['debug_code']
        status, out = self.call('/auth/otp/verify', {'phone': phone, 'code': code, **signup})
        self.assertEqual(status, 200, out)
        if out.get('needs_signup'):
            status, out = self.call('/auth/otp/verify', {'phone': phone, 'code': code, **signup})
            self.assertEqual(status, 200, out)
        return out

    def test_signup_records_consents(self):
        out = self.login('+201000007001', role='candidate', name='Consent Cand', lang='ar_001',
                         consents={'terms': True, 'video': True, 'transfer': True, 'marketing': False})
        self.assertEqual(out['user']['consent_needed'], [])
        partner = self.env['res.users'].search([('login', '=', '+201000007001')]).partner_id
        rows = self.env['jabjob.consent'].search([('partner_id', '=', partner.id)])
        self.assertEqual(set(rows.mapped('purpose')), {'terms', 'video', 'transfer', 'marketing'})
        self.assertTrue(all(r.version == POLICY_VERSION and r.channel == 'signup' and r.ip for r in rows))
        self.assertIn('موافق', rows.filtered(lambda r: r.purpose == 'video').text)  # the Arabic words shown
        self.assertFalse(partner.jabjob_marketing_ok)
        cand = self.env['jabjob.candidate'].search([('partner_id', '=', partner.id)])
        self.assertTrue(cand.consent_date)
        with self.assertRaises(UserError):
            rows[0].write({'granted': False})  # evidence cannot be edited

    def test_old_app_signup_and_update_gate(self):
        # Older app: only 'consent' for candidates, nothing for employers
        out = self.login('+201000007002', role='candidate', name='Old App', consent=True)
        self.assertEqual(out['user']['consent_needed'], [])
        self.call('/auth/logout', {})
        out = self.login('+201000007003', role='employer', name='Boss', company_name='Old Co')
        self.assertEqual(out['user']['consent_needed'], ['terms', 'transfer'])
        status, out = self.call('/privacy/consents', {'choices': {'terms': True, 'transfer': True},
                                                     'channel': 'update'})
        self.assertEqual(status, 200, out)
        self.assertEqual(out['missing'], [])
        status, me = self.call('/me')
        self.assertEqual(me['user']['consent_needed'], [])
        # Refusing a required consent is not possible: delete the account instead
        status, out = self.call('/privacy/consents', {'choices': {'transfer': False}})
        self.assertEqual(status, 400)

    def test_withdraw_video_consent_unpublishes(self):
        user, cand = make_candidate(self.env, '+201000007004', 'Withdraw Me')
        self.env['jabjob.consent'].record(user.partner_id, {'terms': True, 'video': True, 'transfer': True},
                                          channel='signup')
        self.assertEqual(cand.video_ids.state, 'published')
        self.authenticate(None, None)
        self.login('+201000007004')
        status, out = self.call('/privacy/consents', {'choices': {'video': False, 'marketing': True}})
        self.assertEqual(status, 200, out)
        cand.invalidate_recordset()
        self.assertFalse(cand.consent_date)
        self.assertEqual(cand.video_ids.state, 'uploaded')
        self.assertTrue(user.partner_id.jabjob_marketing_ok)
        self.assertIn('video', out['missing'])
        req = self.env['jabjob.data.request'].search([('partner_id', '=', user.partner_id.id), ('kind', '=', 'withdraw')])
        self.assertEqual(req.state, 'done')
        # Publishing again needs the consent again
        status, out = self.call(f'/candidate/videos/{cand.video_ids.id}/publish', {})
        self.assertEqual(status, 400)

    def test_export_and_requests(self):
        user, cand = make_candidate(self.env, '+201000007005', 'Export Me')
        self.login('+201000007005')
        status, data = self.call('/privacy/export')
        self.assertEqual(status, 200, data)
        self.assertEqual(data['account']['name'], 'Export Me')
        self.assertEqual(len(data['videos']), 1)
        self.assertIn('script', data['videos'][0])
        self.assertNotIn('storage_key', data['videos'][0])
        self.assertTrue(data['languages'])
        self.assertTrue(self.env['jabjob.data.request'].search([('partner_id', '=', user.partner_id.id),
                                                                ('kind', '=', 'access'), ('state', '=', 'done')]))
        status, out = self.call('/privacy/request', {'kind': 'correct', 'details': 'My area is wrong'})
        self.assertEqual(status, 200, out)
        req = self.env['jabjob.data.request'].browse(out['id'])
        self.assertEqual(req.state, 'new')
        self.assertTrue(req.due > fields.Date.today())
        # employer export works too
        self.call('/auth/logout', {})
        make_employer(self.env, '+201000007006')
        self.login('+201000007006')
        status, data = self.call('/privacy/export')
        self.assertEqual(status, 200, data)
        self.assertIn('jobs_you_created', data)

    def test_working_days(self):
        # Thursday 17 Dec 2026 + 2 working days = Monday 21 Dec (Friday and Saturday off)
        self.assertEqual(_add_working_days(fields.Date.to_date('2026-12-17'), 2), fields.Date.to_date('2026-12-21'))

    def test_marketing_broadcast_only_to_opt_ins(self):
        u1, _c1 = make_candidate(self.env, '+201000007007', 'Yes Please', publish=False)
        u2, _c2 = make_candidate(self.env, '+201000007008', 'No Thanks', publish=False)
        self.env['jabjob.consent'].record(u1.partner_id, {'marketing': True})
        b = self.env['jabjob.broadcast'].create({'name': 'Offer', 'audience': 'candidates', 'body_en': 'Hi'})
        b.action_send()
        Inbox = self.env['jabjob.inbox']
        self.assertTrue(Inbox.search([('user_id', '=', u1.id), ('kind', '=', 'broadcast')]))
        self.assertFalse(Inbox.search([('user_id', '=', u2.id), ('kind', '=', 'broadcast')]))

    def test_retention(self):
        now = fields.Datetime.now()
        Ret = self.env['jabjob.retention']
        # sign-in codes older than 7 days
        otp = self.env['jabjob.otp'].create({'phone': '+201000007009', 'code_hash': 'x', 'expires': now})
        self.env.cr.execute('UPDATE jabjob_otp SET create_date=%s WHERE id=%s', (now - timedelta(days=8), otp.id))
        # an unused account: warned first, deleted 30 days later
        user, cand = make_candidate(self.env, '+201000007010', 'Gone Quiet')
        partner = user.partner_id
        partner.jabjob_last_active = now - timedelta(days=720)
        # a video answer for a job closed long ago
        emp, org = make_employer(self.env, '+201000007011')
        job = self.env['hr.job'].create({'name': 'Old job', 'is_jabjob': True, 'employer_id': org.id,
                                         'jabjob_state': 'closed'})
        app = self.env['hr.applicant'].create({'job_id': job.id, 'jabjob_candidate_id': cand.id,
                                               'partner_name': cand.name})
        reply = self.env['jabjob.video'].create({'candidate_id': cand.id, 'kind': 'reply', 'applicant_id': app.id,
                                                 'storage_backend': 'local'})
        reply.store_local(b'x', 'video/webm')
        self.env.flush_all()
        self.env.cr.execute('UPDATE jabjob_video SET create_date=%s WHERE id=%s', (now - timedelta(days=400), reply.id))
        self.env.cr.execute('UPDATE hr_applicant SET write_date=%s WHERE id=%s', (now - timedelta(days=400), app.id))
        self.env.invalidate_all()
        done = Ret._cron_run(commit=False)
        self.assertFalse(otp.exists())
        self.assertEqual(reply.state, 'deleted')
        self.assertEqual(done['_clean_inactive_accounts'], {'warned': 1, 'deleted': 0})
        self.assertTrue(partner.jabjob_retention_warned)
        self.assertTrue(user.active)
        # 31 days later, still not back: deleted
        partner.jabjob_retention_warned = now - timedelta(days=31)
        done = Ret._cron_run(commit=False)
        self.assertEqual(done['_clean_inactive_accounts']['deleted'], 1)
        user.invalidate_recordset()
        self.assertFalse(user.active)
        self.assertTrue(self.env['jabjob.data.request'].search([('partner_id', '=', partner.id), ('kind', '=', 'delete')]))
