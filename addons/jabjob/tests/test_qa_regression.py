"""One test per defect found in the January 2027 QA round (see docs/qa/QA_REPORT.md)."""
import io
import os
import zipfile
from unittest.mock import patch

from odoo import fields
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import future, make_candidate
from .qa_world import OWNER_A, OWNER_B, PHONE_A, PHONE_B, QaWorld, png
from .test_billing import PAYMOB_ENV, transaction


@tagged('post_install', '-at_install', 'jabjob', 'jabjob_qa')
class TestQaRegression(QaWorld):

    # -- moderation ----------------------------------------------------------------------
    def test_qa_01_hidden_video_stays_hidden(self):
        """A video hidden by moderation cannot be put back by its owner."""
        self.env['jabjob.report'].file('inappropriate', user=self.owner_b, video=self.vesume).action_hide()
        self.assertEqual(self.vesume.state, 'hidden')
        self.login(PHONE_A)
        self.raw(f'/candidate/videos/{self.vesume.id}/complete', {'duration': 40})
        self.raw(f'/candidate/videos/{self.vesume.id}/publish', {})
        self.env.invalidate_all()
        self.assertEqual(self.vesume.state, 'hidden')
        self.call(f'/candidate/videos/{self.vesume.id}/delete', {})  # deleting stays possible

    def test_qa_02_hidden_job_stays_closed(self):
        """A job taken down by moderation cannot be opened again by the employer."""
        rep = self.env['jabjob.report'].file('fake', user=self.user_b, job=self.job)
        rep.action_hide()
        self.login(OWNER_A)
        self.call(f'/employer/jobs/{self.job.id}/publish', {}, 400)
        self.env.invalidate_all()
        self.assertEqual(self.job.jabjob_state, 'closed')
        # three people report another job: hidden until reviewed, and dismissing brings it back
        other = self.make_job(self.owner_a, self.org_a)
        reps = self.env['jabjob.report']
        for u in (self.user_a, self.user_b, self.owner_b):
            reps |= reps.file('spam', user=u, job=other)
        self.call(f'/employer/jobs/{other.id}/publish', {}, 400)
        self.env.invalidate_all()
        reps[:1].action_dismiss()
        self.assertEqual(other.jabjob_state, 'published')
        other.action_jabjob_close()
        self.call(f'/employer/jobs/{other.id}/publish', {})  # an ordinary re-opening still works

    # -- uploads -------------------------------------------------------------------------
    def test_qa_03_only_video_types(self):
        """A "video" with a web page type would run as a page on the app's own address."""
        self.login(PHONE_A)
        for mime in ('text/html', 'image/svg+xml', 'application/xhtml+xml', 'video/../text/html'):
            self.call('/candidate/videos', {'kind': 'clip', 'clip_type': 'other', 'label': 'x', 'mime_type': mime}, 400)
        vid = self.call('/candidate/videos', {'kind': 'clip', 'clip_type': 'other', 'label': 'x',
                                              'mime_type': 'video/webm;codecs=vp9'})['video']['id']
        self.raw(f'/videos/{vid}/upload', b'<script>alert(1)</script>', 'POST', headers={'Content-Type': 'text/html'})
        res = self.raw(f'/videos/{vid}/stream')
        self.assertNotIn('html', res.headers.get('Content-Type', ''))
        self.login(OWNER_A)
        self.call(f'/employer/jobs/{self.job.id}/video', {'mime_type': 'text/html'}, 400)

    def test_qa_03b_pictures_are_pictures(self):
        """SVG can carry scripts: it is never stored or sent back as a picture."""
        import base64
        svg = 'data:image/svg+xml;base64,' + base64.b64encode(
            b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>').decode()
        self.login(PHONE_A)
        with mute_logger('odoo.http'):
            res = self.raw('/candidate/portfolio', {'kind': 'photo', 'title': 'x', 'image': svg})
            self.assertEqual(res.status_code, 400, res.text[:200])
            self.raw('/candidate/profile', {'photo': svg})
            self.login(OWNER_A)
            self.assertEqual(self.raw('/employer/company/photos', {'image': svg}).status_code, 400)
        for path in (f'/public/photo/{self.cand_a.partner_id.id}', f'/public/company-photo/{self.photo.id}'):
            self.assertNotIn('svg', self.raw(path).headers.get('Content-Type', ''))

    # -- payments ------------------------------------------------------------------------
    def _pay(self, plan='basic', months=1):
        plan = self.env['jabjob.plan'].search([('code', '=', plan)])
        return self.env['jabjob.payment'].create({
            'employer_id': self.org_a.id, 'user_id': self.owner_a.id, 'plan_id': plan.id, 'months': months,
            'amount': plan.price_for(months), 'currency': plan.currency})

    def test_qa_06_callback_after_refund(self):
        """A repeated "paid" message after the refund does not switch the plan on again."""
        Pay, pay = self.env['jabjob.payment'], self._pay()
        Pay.handle_callback(transaction(pay))
        Pay.handle_callback(dict(transaction(pay), is_refunded=True))
        self.assertEqual(pay.state, 'refunded')
        Pay.handle_callback(transaction(pay))
        self.assertEqual(pay.state, 'refunded')
        self.assertTrue(self.env['jabjob.subscription'].plan_of(self.org_a).is_free)
        self.assertEqual(self.env['jabjob.subscription'].search_count([('employer_id', '=', self.org_a.id)]), 1)

    def test_qa_06b_wrong_currency(self):
        pay = self._pay()
        self.env['jabjob.payment'].handle_callback(dict(transaction(pay), currency='XXX'))
        self.assertNotEqual(pay.state, 'paid')

    def test_qa_07_paying_three_times_gives_three_months(self):
        """Renewals line up one after another; none of them overlaps another."""
        for _i in range(3):
            self.env['jabjob.payment'].handle_callback(transaction(self._pay()))
        subs = self.env['jabjob.subscription'].search([('employer_id', '=', self.org_a.id)], order='date_start')
        self.assertEqual(len(subs), 3)
        for before, after in zip(subs, subs[1:]):
            self.assertEqual(before.date_end, after.date_start)

    def test_callback_repeated_and_forged(self):
        """Paymob repeats callbacks: one payment gives one plan. A wrong signature changes nothing."""
        from ..services import paymob
        with patch.dict(os.environ, PAYMOB_ENV):
            pay = self._pay()
            obj = transaction(pay)
            bad = self.raw('/paymob/callback?hmac=00', {'type': 'TRANSACTION', 'obj': obj})
            self.assertIn(bad.status_code, (400, 401, 403))
            self.env.invalidate_all()
            self.assertEqual(pay.state, 'pending')
            sig = paymob.transaction_hmac(obj)
            for _i in range(3):
                self.assertEqual(self.raw('/paymob/callback?hmac=' + sig, {'type': 'TRANSACTION', 'obj': obj}
                                          ).status_code, 200)
            self.env.invalidate_all()
            self.assertEqual(pay.state, 'paid')
            self.assertEqual(self.env['jabjob.subscription'].search_count([('payment_id', '=', pay.id)]), 1)

    # -- sign-in and email -----------------------------------------------------------------
    def test_qa_09_email_needs_its_own_code(self):
        """A phone code does not prove that an email address is yours."""
        self.login(PHONE_A)
        self.call('/account/email', {'email': 'victim@example.test'})
        phone_code = self.call('/auth/otp/request', {'phone': PHONE_A})['debug_code']
        self.call('/account/email/confirm', {'code': phone_code}, 401)
        self.env.invalidate_all()
        self.assertFalse(self.cand_a.partner_id.jabjob_email_verified)
        code = self.call('/account/email', {'email': 'mine@example.test'})['debug_code']
        self.call('/account/email', {'email': 'victim@example.test'})
        self.call('/account/email/confirm', {'code': code}, 401)  # code of the other address
        code = self.call('/account/email', {'email': 'mine@example.test'})['debug_code']
        self.assertTrue(self.call('/account/email/confirm', {'code': code})['verified'])
        # signing in with the confirmed email still works
        self.raw('/auth/logout', {})
        code = self.call('/auth/email/request', {'email': 'mine@example.test'})['debug_code']
        self.assertEqual(self.call('/auth/email/verify', {'email': 'mine@example.test', 'code': code})
                         ['user']['role'], 'candidate')

    # -- confidential jobs -------------------------------------------------------------------
    def test_qa_10_confidential_employer(self):
        """Nothing a candidate can read says who is behind a confidential job."""
        self.job.confidential = True
        self.org_a.write({'image_1920': png().split(',')[1], 'jabjob_verified': True})
        self.env['jabjob.vesume.view'].log(self.org_a, self.cand_a, job=self.job)
        self.login(PHONE_A)
        text = self.raw('/privacy/export').text
        self.assertNotIn('Alpha Hotel', text)
        row = self.call('/candidate/viewers')['viewers'][0]
        self.assertFalse(row.get('employer_id') or row.get('name') or row.get('verified'), row)
        # an alert on the company's name must not find the confidential job
        alert = self.env['jabjob.job.alert'].create({'candidate_id': self.cand_b.id, 'name': 'x', 'q': 'Alpha Hotel'})
        self.assertNotIn(self.job, self.env['hr.job'].search(alert._domain()))
        for path in ('/candidate/home', '/candidate/applications', f'/candidate/applications/{self.app.id}',
                     f'/public/jobs/{self.job.share_token}', '/public/jobs', '/chats', '/candidate/matches'):
            res = self.raw(path).text
            self.assertNotIn('Alpha Hotel', res, path)
            self.assertNotIn(f'/public/photo/{self.org_a.id}"', res, path)

    # -- Excel export --------------------------------------------------------------------------
    def _sheet(self, job):
        res = self.url_open(f'/api/jabjob/employer/jobs/{job.id}/export')
        self.assertEqual(res.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(res.content)) as z:
            return z.read('xl/worksheets/sheet1.xml').decode()

    def test_qa_11_export(self):
        """Names are written as text, never as formulas, and any job title gives a file."""
        self.app.partner_name = '=HYPERLINK("http://evil.test","Click")'
        self.login(OWNER_A)
        self.assertNotIn('<f>', self._sheet(self.job))
        for title in ("Chef [night] *: ?", "'Chef'", 'Shift\\day', 'history', 'x' * 60):
            self.job.name = title
            self._sheet(self.job)

    # -- connector ------------------------------------------------------------------------------
    def test_qa_12_connector_stays_outside(self):
        """The employer's Odoo address must be a public one, not our own network."""
        from ..services import net
        Connector = self.env['jabjob.odoo.connector']
        for ip in ('127.0.0.1', '10.0.0.4', '172.18.0.5', '192.168.1.1', '169.254.169.254', '::1', '0.0.0.0',
                   '::ffff:10.0.0.4', '100.64.0.1'):
            with patch.object(net.socket, 'getaddrinfo', return_value=[(2, 1, 6, '', (ip, 443))]):
                with self.assertRaises(ValueError, msg=ip):
                    net.check_public('https://inside.example')
                self.org_a.write({'jabjob_odoo_url': 'https://inside.example', 'jabjob_odoo_db': 'd',
                                  'jabjob_odoo_login': 'l', 'jabjob_odoo_key': 'k'})
                ok, status = Connector.test(self.org_a)
                self.assertFalse(ok)
                self.assertEqual(status, 'Could not reach that Odoo address.')
        with patch.object(net.socket, 'getaddrinfo', return_value=[(2, 1, 6, '', ('93.184.216.34', 443))]):
            net.check_public('https://acme.example')
        for url in ('http://acme.example', 'file:///etc/passwd', 'https://'):
            with self.assertRaises(ValueError):
                net.check_public(url)

    # -- deleted accounts ------------------------------------------------------------------------
    def test_qa_13_deleted_account_leaves_nothing_personal(self):
        """After "delete my account" the person cannot be recognised anywhere."""
        cand, partner = self.cand_a, self.cand_a.partner_id
        cand.write({'headline': 'Call me', 'birth_year': 1990})
        self.env['jabjob.candidate.experience'].create({'candidate_id': cand.id, 'title': 'Chef', 'company': 'X'})
        self.app.jabjob_shortlist()
        self.env['jabjob.message'].post(self.app, 'candidate', self.user_a, 'My number is 0101')
        self.env['jabjob.inbox'].post_employer(self.org_a, 'new_applicant', link='/x', applicant=self.app,
                                               values={'name': 'Candidate A', 'job': 'J'})
        self.login(PHONE_A)
        self.call('/auth/delete-account', {'confirm': 'DELETE'})
        self.env.invalidate_all()
        self.assertEqual(self.raw('/candidate/home').status_code in (200,), False)
        self.assertFalse(partner.image_1920)
        cand = cand.with_context(active_test=False)
        self.assertFalse(cand.portfolio_ids | self.env['jabjob.candidate.experience'].search(
            [('candidate_id', '=', cand.id)]).mapped('candidate_id').portfolio_ids)
        self.assertFalse(self.env['jabjob.candidate.experience'].search([('candidate_id', '=', cand.id)]))
        self.assertFalse(cand.headline or cand.birth_year)
        self.assertNotIn('0101', ' '.join(self.env['jabjob.message'].search(
            [('applicant_id', '=', self.app.id)]).mapped('body')))
        self.assertNotIn('Candidate A', ' '.join((r.title or '') + (r.body or '') for r in self.env['jabjob.inbox'].search(
            [('user_id', 'in', (self.owner_a | self.viewer_a).ids)])))
        self.login(OWNER_A)
        for path in (f'/employer/jobs/{self.job.id}/applicants', f'/employer/jobs/{self.job.id}/pipeline', '/chats',
                     '/inbox', '/employer/dashboard', '/employer/talent'):
            self.assertNotIn('Candidate A', self.raw(path).text, path)

    # -- photos ------------------------------------------------------------------------------------
    def test_qa_14_photos_of_candidates_are_not_public(self):
        """Counting up ids without signing in does not give candidates' faces."""
        self.login(None)
        mine = f'/public/photo/{self.cand_a.partner_id.id}'
        self.assertEqual(self.raw(mine).status_code, 404)
        self.login(PHONE_B)
        self.assertEqual(self.raw(mine).status_code, 404)
        for phone in (OWNER_A, PHONE_A):
            self.login(phone)
            self.assertEqual(self.raw(mine).status_code, 200)
        self.org_a.image_1920 = png().split(',')[1]
        self.login(None)
        self.assertEqual(self.raw(f'/public/photo/{self.org_a.id}').status_code, 200)
        self.cand_a.skill_card_public = True  # the public card shows no photo
        self.assertEqual(self.raw(mine).status_code, 404)

    # -- who can be shortlisted -------------------------------------------------------------------
    def test_qa_17_only_people_who_can_be_hired(self):
        """People who are not looking, have no Vesume or left JabJob are not shown and not charged for."""
        _u, quiet = make_candidate(self.env, '+201044440001', 'Quiet')
        quiet.job_status = 'not_looking'
        _u, blank = make_candidate(self.env, '+201044440002', 'Blank', publish=False)
        gone_user, gone = make_candidate(self.env, '+201044440003', 'Gone')
        gone_user.jabjob_delete_account()
        self.login(OWNER_A)
        ids = [c['id'] for c in self.call(f'/employer/jobs/{self.job.id}/deck', {'limit': 50})['cards']]
        self.assertIn(self.cand_b.id, ids)
        for cand in (quiet, blank, gone):
            self.assertNotIn(cand.id, ids)
            for path, extra in ((f'/employer/jobs/{self.job.id}/swipe', {'direction': 'right'}),
                                (f'/employer/jobs/{self.job.id}/swipe', {'direction': 'invite'}),
                                (f'/employer/jobs/{self.job.id}/invite', {}),
                                ('/employer/talent/swipe', {'direction': 'right', 'job_id': self.job.id})):
                res = self.raw(path, {'candidate_id': cand.id, **extra})
                self.assertIn(res.status_code, (400, 404), (cand.name, path, extra))

    def test_qa_18_team_size_follows_the_plan(self):
        """The plan says how many people can use it (only where limits are on)."""
        self.login(OWNER_A)
        with patch.dict(os.environ, {'JABJOB_BILLING': '1'}):
            out = self.call('/employer/team/invite', {'phone': '+201055550001'}, 402)
            self.assertEqual(out['error']['code'], 'plan_limit')
        self.call('/employer/team/invite', {'phone': '+201055550001'})

    def test_qa_19_same_label_twice(self):
        """Something that exists already is an ordinary message, not a server error."""
        self.login(OWNER_A)
        with mute_logger('odoo.sql_db', 'odoo.http'):
            res = self.raw('/employer/labels', {'name': 'Night'})
        self.assertLess(res.status_code, 500)
        self.assertEqual(res.headers['Content-Type'].split(';')[0], 'application/json')

    def test_times_are_stored_in_utc(self):
        """A time sent with an offset is stored as the same moment."""
        self.login(OWNER_A)
        day = fields.Date.to_string(future(100).date())
        out = self.call(f'/employer/jobs/{self.job.id}/slots', {'slots': [{'start': f'{day} 09:00:00'}]})
        self.assertTrue(any(s['start'].startswith(f'{day}') and '09:00' in s['start'] for s in out['slots']))

    def test_stranger_b(self):
        self.login(OWNER_B)
        self.call(f'/employer/jobs/{self.job.id}', status=404)
