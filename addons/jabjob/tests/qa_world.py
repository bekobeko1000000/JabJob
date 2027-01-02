"""Shared fixture for the QA suite (docs/qa): two companies, two candidates and one of everything,
so access rules, the contact paywall and error handling can be checked on every endpoint."""
import base64
import io
import json
import os
from unittest.mock import patch

from odoo.tests import HttpCase

from .common import chat_job, future, make_candidate, make_employer

PHONE_A = '+201011112222'      # candidate A: the number the paywall protects
PHONE_B = '+201011113333'
OWNER_A, VIEWER_A, OWNER_B = '+201011114444', '+201011115555', '+201011116666'


def png(colour='red', size=(40, 40)):
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', size, colour).save(buf, 'PNG')
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()


class QaCase(HttpCase):
    """HttpCase with JSON helpers and quick sign-in by phone."""

    def setUp(self):
        super().setUp()
        # The same answers on a machine where plan limits are on; the tests about limits switch them on
        limits = patch.dict(os.environ, {'JABJOB_BILLING': ''})
        limits.start()
        self.addCleanup(limits.stop)
        self.env['ir.config_parameter'].sudo().set_param('jabjob.otp_debug', 'True')
        p = patch.dict(os.environ, {'JABJOB_STORAGE': 'local'})
        p.start()
        self.addCleanup(p.stop)

    def raw(self, path, data=None, method=None, headers=None):
        method = method or ('POST' if data is not None else 'GET')
        head = {'Content-Type': 'application/json', 'X-JabJob': '1', **(headers or {})}
        if data is not None and not isinstance(data, (bytes, str)):
            data = json.dumps(data)
        return self.url_open('/api/jabjob' + path, data=data, headers=head, method=method, allow_redirects=False)

    def call(self, path, data=None, status=200, method=None):
        res = self.raw(path, data, method)
        self.assertEqual(res.status_code, status, f'{path}: {res.text[:500]}')
        return res.json()

    def login(self, phone):
        self.raw('/auth/logout', {})
        if not phone:
            return None
        code = self.call('/auth/otp/request', {'phone': phone})['debug_code']
        return self.call('/auth/otp/verify', {'phone': phone, 'code': code})

    def consent(self, user):
        self.env['jabjob.consent'].record(
            user.partner_id, {'terms': True, 'video': True, 'transfer': True}, channel='signup', user=user)

    def make_job(self, user, org, text='I need 2 receptionists in Dubai Marina, fluent English, full time, '
                                       '9000 to 11000 AED per month'):
        job, _ = chat_job(self.env, user, org, [text])
        job.action_jabjob_publish()
        return job


class QaWorld(QaCase):
    """Company A (owner, viewer) with a job candidate A applied to; company B and candidate B are strangers."""

    def setUp(self):
        super().setUp()
        env = self.env
        self.owner_a, self.org_a = make_employer(env, OWNER_A, 'Owner A', 'Alpha Hotel')
        self.owner_b, self.org_b = make_employer(env, OWNER_B, 'Owner B', 'Beta Hotel')
        env['jabjob.team.invite'].invite(self.org_a, VIEWER_A, 'Viewer', 'viewer', self.owner_a, 'http://x')
        self.viewer_a = env['res.users'].jabjob_signup(VIEWER_A, 'employer', 'Viewer A')
        self.user_a, self.cand_a = make_candidate(env, PHONE_A, 'Candidate A')
        self.user_b, self.cand_b = make_candidate(env, PHONE_B, 'Candidate B')
        for u in self.owner_a | self.owner_b | self.viewer_a | self.user_a | self.user_b:
            self.consent(u)
        self.cand_a.partner_id.write({'email': 'cand.a@example.test', 'image_1920': png().split(',')[1]})
        self.job = self.make_job(self.owner_a, self.org_a)
        self.job_b = self.make_job(self.owner_b, self.org_b)
        self.app = env['jabjob.candidate'].create_application(self.cand_a, self.job)
        self.question = self.job.question_ids[:1]
        self.reply = env['jabjob.video'].create({
            'candidate_id': self.cand_a.id, 'kind': 'reply', 'applicant_id': self.app.id,
            'question_id': self.question.id, 'question_text': self.question.text, 'storage_backend': 'local'})
        self.reply.store_local(b'reply-bytes', 'video/webm')
        self.slot = env['jabjob.slot'].create({'job_id': self.job.id, 'start': future(40), 'mode': 'in_person'})
        self.label = env['jabjob.label'].create({'org_id': self.org_a.id, 'name': 'Night'})
        self.qset = env['jabjob.question.set'].save_for(self.org_a, 'Desk', [{'text': 'Why?', 'max_seconds': 60}])
        self.item = env['jabjob.portfolio.item'].create(
            {'candidate_id': self.cand_a.id, 'kind': 'photo', 'title': 'Work', 'image': png('blue').split(',')[1]})
        self.alert = env['jabjob.job.alert'].create({'candidate_id': self.cand_a.id, 'name': 'All'})
        self.photo = env['jabjob.company.photo'].create({'org_id': self.org_a.id, 'image': png('green').split(',')[1]})
        self.invite = env['jabjob.team.invite'].invite(
            self.org_a, '+201011117777', 'New', 'recruiter', self.owner_a, 'http://x')
        self.vesume = self.cand_a.best_vesume_id
