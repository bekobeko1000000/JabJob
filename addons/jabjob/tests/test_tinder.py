"""Swipe-app moments: invite-to-apply stars, super apply, matches, in-place apply with undo."""
import json
import os
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import HttpCase, TransactionCase, tagged

from .common import make_candidate, make_employer
from .test_closing import _job


@tagged('post_install', '-at_install', 'jabjob')
class TestTinderModels(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.emp_user, cls.org = make_employer(env, '+971500900001')
        cls.sara_user, cls.sara = make_candidate(env, '+971500900010', 'Sara')
        cls.lina_user, cls.lina = make_candidate(env, '+971500900011', 'Lina')
        cls.job = _job(env, cls.emp_user, cls.org)

    def test_invite_then_apply_is_a_match(self):
        Swipe = self.env['jabjob.swipe']
        swipe, app = Swipe.do_swipe(self.job, self.lina, 'invite', self.emp_user)
        self.assertFalse(app, 'an invitation does not use an unlock or create an applicant')
        inv = swipe.invite_id
        self.assertEqual(inv.state, 'open')
        msg = self.env['jabjob.notification'].search(
            [('kind', '=', 'invite'), ('partner_id', '=', self.lina.partner_id.id)])
        self.assertIn(self.job.name, msg.body)
        self.assertNotIn(self.lina, [r[0] for r in Swipe.deck(self.job)[1]], 'invited people leave the deck')
        app = inv.answer(True)
        self.assertEqual(app.jabjob_status, 'shortlisted')
        self.assertIn(app, self.lina.unseen_matches())
        self.assertTrue(self.env['jabjob.inbox'].search([('kind', '=', 'invite_accepted')]))
        with self.assertRaises(UserError):
            inv.answer(True)

    def test_invite_undo_and_decline(self):
        Swipe = self.env['jabjob.swipe']
        swipe, _app = Swipe.do_swipe(self.job, self.lina, 'invite', self.emp_user)
        inv = swipe.invite_id
        Swipe.undo_last(self.job, self.emp_user)
        self.assertFalse(inv.exists())
        swipe, _app = Swipe.do_swipe(self.job, self.lina, 'invite', self.emp_user)
        swipe.invite_id.answer(False)
        self.assertEqual(swipe.invite_id.state, 'declined')

    def test_star_on_applicant_shortlists(self):
        self.env['jabjob.candidate'].create_application(self.sara, self.job)
        swipe, app = self.env['jabjob.swipe'].do_swipe(self.job, self.sara, 'invite', self.emp_user)
        self.assertEqual(swipe.direction, 'right')
        self.assertEqual(app.jabjob_status, 'shortlisted')


@tagged('post_install', '-at_install', 'jabjob')
class TestTinderApi(HttpCase):

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param('jabjob.otp_debug', 'True')
        env_patch = patch.dict(os.environ, {'JABJOB_STORAGE': 'local'})
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def call(self, path, data=None):
        headers = {'Content-Type': 'application/json', 'X-JabJob': '1'}
        res = self.url_open('/api/jabjob' + path, data=json.dumps(data) if data is not None else None,
                            headers=headers, method='POST' if data is not None else 'GET')
        return res.status_code, res.json()

    def login(self, phone):
        _s, out = self.call('/auth/otp/request', {'phone': phone})
        status, out = self.call('/auth/otp/verify', {'phone': phone, 'code': out['debug_code']})
        self.assertEqual(status, 200, out)

    def test_super_apply_undo_match_and_interested(self):
        emp_user, org = make_employer(self.env, '+971500910001')
        _u, sara = make_candidate(self.env, '+971500910010', 'Sara')
        job = _job(self.env, emp_user, org)
        job2 = _job(self.env, emp_user, org)
        self.login('+971500910010')
        # in-place apply, then undo within minutes
        status, out = self.call('/candidate/apply', {'share_token': job.share_token})
        self.assertEqual(status, 200, out)
        status, out = self.call(f"/candidate/applications/{out['application']['id']}/undo", {})
        self.assertEqual(status, 200, out)
        # super apply: one a day, the employer is told
        status, out = self.call('/candidate/apply', {'share_token': job.share_token, 'super': True})
        self.assertEqual(status, 200, out)
        self.assertEqual(out['super_left'], 0)
        app = self.env['hr.applicant'].browse(out['application']['id'])
        self.assertTrue(app.jabjob_super)
        self.assertTrue(self.env['jabjob.inbox'].search([('kind', '=', 'super_apply'), ('applicant_id', '=', app.id)]))
        status, out = self.call('/candidate/apply', {'share_token': job2.share_token, 'super': True})
        self.assertEqual((status, out['error']['code']), (400, 'super_used'))
        # the employer sees the star and says yes: a match
        self.authenticate(None, None)
        self.login('+971500910001')
        status, out = self.call(f'/employer/jobs/{job.id}/deck', {'limit': 5})
        card = [c for c in out['cards'] if c['id'] == sara.id][0]
        self.assertTrue(card['super'])
        status, out = self.call(f'/employer/jobs/{job.id}/swipe', {'candidate_id': sara.id, 'direction': 'right'})
        self.assertTrue(out['match'])
        _s, dash = self.call('/employer/dashboard')
        self.assertIn('review_faces', dash)
        self.assertIn('next_up', dash)
        mine = [j for j in dash['jobs'] if j['id'] == job.id][0]
        self.assertEqual(mine['funnel']['shortlisted'], 1)
        self.assertIn('views', dash['week'])
        # back to Sara: the match screen, once
        self.authenticate(None, None)
        self.login('+971500910010')
        _s, out = self.call('/candidate/matches')
        self.assertEqual([m['applicant_id'] for m in out['matches']], [app.id])
        self.call('/candidate/matches/seen', {'ids': [app.id]})
        _s, out = self.call('/candidate/matches')
        self.assertEqual(out['matches'], [])
        _s, out = self.call('/candidate/interested')
        self.assertEqual(len(out['matches']), 1)
        self.assertEqual(out['viewers'][0]['name'], org.name)
        _s, out = self.call(f'/public/jobs/{job.share_token}')
        self.assertIn('covers', out['job'])
