import json
import os
from unittest.mock import patch

from odoo.tests import HttpCase, tagged

from .common import chat_job, make_candidate, make_employer


@tagged('post_install', '-at_install', 'jabjob')
class TestScreening(HttpCase):
    """The screening link: Vesume and the job's questions in one sitting, before any shortlisting."""

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param('jabjob.otp_debug', 'True')
        env_patch = patch.dict(os.environ, {'JABJOB_STORAGE': 'local'})
        env_patch.start()
        self.addCleanup(env_patch.stop)
        self.emp_user, self.org = make_employer(self.env, '+201001110001')
        self.job, _r = chat_job(self.env, self.emp_user, self.org, [
            'I need 2 English speaking receptionists for our hotel in Dubai Marina, full time, fluent English, '
            'salary 8000 to 10000 AED'])
        self.job.question_ids.unlink()
        for i, text in enumerate(['Why this hotel?', 'Tell us about a hard guest.']):
            self.env['jabjob.job.question'].create({'job_id': self.job.id, 'sequence': i, 'text': text})
        self.job.action_jabjob_publish()
        self.token = self.job.jabjob_ensure_screen_token()

    def call(self, path, data=None, status=200):
        res = self.url_open('/api/jabjob' + path, data=json.dumps(data) if data is not None else None,
                            headers={'Content-Type': 'application/json', 'X-JabJob': '1'},
                            method='POST' if data is not None else 'GET')
        self.assertEqual(res.status_code, status, res.text)
        return res.json()

    def login(self, phone):
        code = self.call('/auth/otp/request', {'phone': phone})['debug_code']
        return self.call('/auth/otp/verify', {'phone': phone, 'code': code})

    def outsider(self, phone='+201001110002'):
        """Someone sent here from another website: no languages or area on the profile."""
        _user, cand = make_candidate(self.env, phone, 'Mona Outside')
        cand.language_line_ids.unlink()
        cand.area_id = False
        return cand

    def apply(self, token=None):
        return self.call('/candidate/apply', {'share_token': token or self.token})['application']

    def answer(self, app, question):
        video = self.call('/candidate/videos', {'kind': 'reply', 'applicant_id': app['id'],
                                                'question_id': question['id']})['video']
        rec = self.env['jabjob.video'].browse(video['id'])
        rec.store_local(b'fake-webm-bytes', 'video/webm')
        self.call(f"/candidate/videos/{video['id']}/complete", {'duration': 12})

    def deck_names(self):
        _total, rows = self.env['jabjob.swipe'].deck(self.job)
        return [r[0].name for r in rows]

    def new_applicant_posts(self):
        return self.env['jabjob.inbox'].search_count([('kind', '=', 'new_applicant'),
                                                      ('applicant_id.job_id', '=', self.job.id)])

    def test_one_sitting(self):
        cand = self.outsider()
        public = self.call(f'/public/jobs/{self.token}')['job']
        self.assertTrue(public['screening'])
        self.assertEqual(public['question_count'], 2)
        self.login('+201001110002')
        app = self.apply()
        rec = self.env['hr.applicant'].browse(app['id'])
        self.assertTrue(app['screening_open'])
        self.assertEqual(len(app['questions']), 2)
        # not finished: the employer is not told and does not see the card
        self.assertNotIn(cand.name, self.deck_names())
        self.assertEqual(self.new_applicant_posts(), 0)
        self.assertEqual(self.call(f'/public/jobs/{self.token}')['job']['answer_application'], app['id'])
        self.answer(app, app['questions'][0])
        self.call(f"/candidate/applications/{app['id']}/submit", {}, status=400)
        self.answer(app, app['questions'][1])
        out = self.call(f"/candidate/applications/{app['id']}/submit", {})['application']
        self.assertEqual(out['status'], 'sent')
        self.assertFalse(out['screening_open'])
        self.assertEqual([s['key'] for s in out['timeline'][:2]], ['applied', 'answers'])
        self.assertTrue(self.new_applicant_posts())
        # finished: first in the deck, even with an empty profile
        self.assertEqual(self.deck_names()[0], cand.name)
        self.login('+201001110001')
        card = self.call(f'/employer/jobs/{self.job.id}/deck', {})['cards'][0]
        self.assertEqual([a['question'] for a in card['answers']], ['Why this hotel?', 'Tell us about a hard guest.'])
        self.call(f'/employer/jobs/{self.job.id}/swipe', {'candidate_id': cand.id, 'direction': 'right'})
        rec.invalidate_recordset()
        self.assertEqual(rec.jabjob_status, 'answers_sent')  # nothing more to ask

    def test_public_link_asks_too(self):
        """The guided flow is the same from the public link: Vesume, then the questions."""
        cand = self.outsider()
        self.login('+201001110002')
        job = self.call(f'/public/jobs/{self.job.share_token}')['job']
        self.assertEqual(job['question_count'], 2)
        self.assertFalse(job['ask_questions'])
        # the job has no role: still nothing to pick
        self.job.jabjob_role_id = False
        self.call('/candidate/videos', {'kind': 'vesume', 'job_token': self.job.share_token})
        app = self.call('/candidate/apply', {'share_token': self.job.share_token, 'interview': True})['application']
        self.assertTrue(app['screening_open'])
        self.assertNotIn(cand.name, self.deck_names())
        for q in app['questions']:
            self.answer(app, q)
        self.call(f"/candidate/applications/{app['id']}/submit", {})
        self.assertEqual(self.deck_names()[0], cand.name)

    def test_public_link_without_questions(self):
        self.job.question_ids.unlink()
        self.outsider()
        self.login('+201001110002')
        app = self.call('/candidate/apply', {'share_token': self.job.share_token, 'interview': True})['application']
        self.assertFalse(app['screening_open'])
        self.assertTrue(self.new_applicant_posts())

    def test_no_vesume_needed(self):
        """The answers are enough: someone without a Vesume applies, and the employer reviews and shortlists."""
        _user, cand = make_candidate(self.env, '+201001110004', 'Tarek Answers', publish=False)
        cand.language_line_ids.unlink()
        self.login('+201001110004')
        self.call('/candidate/apply', {'share_token': self.job.share_token}, status=400)  # a plain apply needs one
        app = self.call('/candidate/apply', {'share_token': self.job.share_token, 'interview': True})['application']
        for q in app['questions']:
            self.answer(app, q)
        self.call(f"/candidate/applications/{app['id']}/submit", {})
        self.login('+201001110001')
        card = self.call(f'/employer/jobs/{self.job.id}/deck', {})['cards'][0]
        self.assertEqual((card['name'], card['vesume'], len(card['answers'])), ('Tarek Answers', None, 2))
        out = self.call(f'/employer/jobs/{self.job.id}/swipe', {'candidate_id': cand.id, 'direction': 'right'})
        self.assertTrue(out['answered'])
        # Talent search shows the same: every answer with its question, and the job they applied for
        found = [c for c in self.call('/employer/talent')['cards'] if c['id'] == cand.id]
        self.assertEqual([a['question'] for a in found[0]['answers']], ['Why this hotel?', 'Tell us about a hard guest.'])
        self.assertEqual(found[0]['applied_job'], {'id': self.job.id, 'title': self.job.name})
        for path in ('applicants', 'pipeline', 'shortlist-pdf', 'export'):
            res = self.url_open(f'/api/jabjob/employer/jobs/{self.job.id}/{path}')
            self.assertIn(res.status_code, (200, 404), path)
        self.call('/employer/dashboard')

    def test_answers_stay_with_the_company(self):
        """Another employer finds the Vesume in Talent search, but not the answers or the application."""
        cand = self.outsider()
        self.login('+201001110002')
        app = self.apply()
        for q in app['questions']:
            self.answer(app, q)
        self.call(f"/candidate/applications/{app['id']}/submit", {})
        make_employer(self.env, '+201001110009', 'Other Co')
        self.login('+201001110009')
        found = [c for c in self.call('/employer/talent')['cards'] if c['id'] == cand.id]
        self.assertEqual((found[0]['answers'], found[0]['applied_job']), ([], None))

    def test_employer_cannot_answer(self):
        self.login('+201001110001')
        self.call('/candidate/apply', {'share_token': self.token, 'interview': True}, status=403)
        self.call('/candidate/videos', {'kind': 'vesume', 'job_token': self.token}, status=403)

    def test_one_tap_apply_then_questions(self):
        cand = self.outsider()
        self.login('+201001110002')
        job = self.call(f'/public/jobs/{self.job.share_token}')['job']
        self.assertFalse(job['screening'])
        self.assertNotIn('screen_token', job)
        app = self.apply(self.job.share_token)
        self.assertFalse(app['screening_open'])
        self.assertEqual(app['questions'], [])
        self.assertTrue(self.new_applicant_posts())
        self.call('/candidate/videos', {'kind': 'reply', 'applicant_id': app['id'],
                                        'question_id': self.job.question_ids[0].id}, status=400)
        self.assertFalse(job.get('ask_questions'))
        shown = cand.name in self.deck_names()
        # the same person then opens a link: the questions open on the same application
        self.assertTrue(self.call(f'/public/jobs/{self.job.share_token}')['job']['ask_questions'])
        self.assertTrue(self.call(f'/public/jobs/{self.token}')['job']['ask_questions'])
        rec = self.env['hr.applicant'].browse(app['id'])
        vesume = rec.vesume_id
        again = self.apply()
        rec.invalidate_recordset()
        self.assertEqual(rec.vesume_id, vesume)
        self.assertFalse(self.call(f'/public/jobs/{self.token}')['job']['ask_questions'])
        self.assertEqual(again['id'], app['id'])
        self.assertTrue(again['screening_open'])
        # the employer could already see them: starting the questions does not hide them
        self.assertEqual(cand.name in self.deck_names(), shown)
        self.assertTrue(rec.jabjob_screening_later)
        self.assertEqual(cand.applicant_ids.ids, [app['id']])

    def test_introduction_is_the_vesume(self):
        """Question 1, "introduce yourself": the job gives the role; a job without one works too."""
        self.outsider()
        self.login('+201001110002')

        def record():
            out = self.call('/candidate/videos', {'kind': 'vesume', 'job_token': self.token})
            return self.env['jabjob.video'].browse(out['video']['id'])
        video = record()
        self.assertEqual(video.role_id, self.job.jabjob_role_id)
        self.job.jabjob_role_id = False
        self.assertFalse(record().role_id)
        self.call('/candidate/videos', {'kind': 'vesume', 'job_token': 'nope'}, status=400)

    def test_employer_sees_link_and_unfinished(self):
        self.outsider()
        self.login('+201001110002')
        self.apply()
        self.login('+201001110001')
        job = self.call(f'/employer/jobs/{self.job.id}')['job']
        self.assertEqual(job['screen_token'], self.token)
        self.assertEqual(job['screening_open'], 1)
        sent = self.call(f'/employer/jobs/{self.job.id}/pipeline')['columns'][0]
        self.assertTrue(sent['cards'][0]['screening_open'])

    def test_closed_job(self):
        self.outsider()
        self.job.action_jabjob_close()
        self.login('+201001110002')
        self.call('/candidate/apply', {'share_token': self.token}, status=404)
        self.assertFalse(self.env['hr.job'].jabjob_by_token('')[0])
