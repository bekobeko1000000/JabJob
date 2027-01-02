"""Every API endpoint, called as every kind of visitor and with broken input.

The list of endpoints comes from Odoo's own routing map, so a new endpoint is covered the day it is added.
"""
import re
from pathlib import Path

from odoo.tests import tagged
from odoo.tools import mute_logger

from .qa_world import OWNER_A, OWNER_B, PHONE_A, PHONE_B, VIEWER_A, QaWorld

API = '/api/jabjob'
CONTROLLERS = Path(__file__).parent.parent / 'controllers'
# Would end the session or the account under test; each has its own test.
SELF_ENDING = ('/auth/logout', '/auth/delete-account')
# Answer 200 to a stranger by design: shared by link or public, or scoped to the caller.
OPEN_WITH_ID = {
    '/public/photo/<int:partner_id>', '/public/company-photo/<int:photo_id>',
    '/public/portfolio/<int:item_id>/image',                # any employer may look at candidates
    '/candidate/videos/<int:video_id>/main',                # refused with a plain message
    '/candidate/follow/<int:org_id>',                       # follow any company
    '/employer/talent/saved/<int:cand_id>/remove',          # own list only
    '/employer/company/photos/<int:photo_id>/delete', '/employer/team/invites/<int:invite_id>/cancel',
    '/employer/labels/<int:label_id>/delete', '/employer/question-sets/<int:set_id>/delete',
    '/candidate/portfolio/<int:item_id>/delete', '/candidate/alerts/<int:alert_id>/delete',
}


def body_keys():
    """Every body key any endpoint reads, taken from the controllers."""
    keys = set()
    for path in CONTROLLERS.glob('*.py'):
        src = path.read_text()
        keys |= set(re.findall(r"(?:data|body\(\)|casting|item|args)\.get\('(\w+)'", src))
        keys |= set(re.findall(r"data\['(\w+)'\]", src)) | set(re.findall(r"'(\w+)' in data", src))
    return sorted(keys - {'confirm'})


GARBAGE = {
    'text': 'abc', 'huge': 99999999999999, 'negative': -1, 'object': {'a': 1}, 'mixed': [1, 'x', None, {}],
    'null': None, 'long': 'x' * 5000, 'true': True, 'float': 1e400, 'nul': 'a\x00b', 'sql': "1' OR '1'='1",
}


@tagged('post_install', '-at_install', 'jabjob', 'jabjob_qa')
class TestQaAccess(QaWorld):

    def routes(self):
        out = []
        for rule in self.env['ir.http'].routing_map().iter_rules():
            if not rule.rule.startswith(API + '/'):
                continue
            routing = rule.endpoint.routing
            for method in sorted(set(routing.get('methods') or ['GET']) - {'HEAD', 'OPTIONS'}):
                out.append((rule.rule[len(API):], method, routing['auth']))
        self.assertGreater(len(out), 180)
        return sorted(set(out))

    def fill(self, rule):
        """The path with company A's and candidate A's own record ids."""
        ids = {
            'job_id': self.job.id, 'app_id': self.app.id, 'candidate_id': self.cand_a.id, 'cand_id': self.cand_a.id,
            'video_id': self.reply.id, 'slot_id': self.slot.id, 'label_id': self.label.id, 'set_id': self.qset.id,
            'item_id': self.item.id, 'alert_id': self.alert.id, 'photo_id': self.photo.id,
            'partner_id': self.viewer_a.partner_id.id, 'org_id': self.org_a.id, 'invite_id': self.invite.id,
            'itv_id': 1, 'token': 'nope', 'slug': 'nope', 'ref': 'JJ-nope',
        }
        return re.sub(r'<(?:\w+:)?(\w+)>', lambda m: str(ids[m.group(1)]), rule)

    def sweep(self, wanted, data=None):
        """Call every wanted endpoint; yields (rule, method, response)."""
        for rule, method, auth in self.routes():
            if rule in SELF_ENDING or not wanted(rule, method, auth):
                continue
            yield rule, method, self.raw(self.fill(rule), data if data is not None else
                                         ({} if method != 'GET' else None), method)

    def test_signed_out_visitor(self):
        """Private endpoints refuse a visitor without a session; public ones never fail."""
        self.login(None)
        bad = []
        for rule, method, res in self.sweep(lambda r, m, a: True):
            private = (rule, method, 'user') in self.routes()
            if res.status_code >= 500 or (private and res.status_code not in (301, 302, 303, 401, 403)):
                bad.append((method, rule, res.status_code))
            self.assertNotIn(PHONE_A[1:], res.text)
        self.assertFalse(bad)

    def test_expired_session(self):
        self.opener.cookies.set('session_id', 'x' * 84)
        self.assertIn(self.raw('/candidate/home').status_code, (301, 302, 303, 401, 403))

    def test_wrong_side(self):
        """A candidate gets nothing from /employer, an employer nothing from /candidate."""
        for phone, prefix in ((PHONE_A, '/employer'), (OWNER_A, '/candidate')):
            self.login(phone)
            bad = [(m, r, res.status_code) for r, m, res in self.sweep(
                lambda r, m, a, p=prefix: r.startswith(p + '/')) if res.status_code not in (403, 404)]
            self.assertFalse(bad, prefix)

    def test_other_peoples_records(self):
        """IDOR: company B and candidate B use the ids of company A and candidate A."""
        before = (self.app.stage_id, self.app.active, self.job.jabjob_state, self.reply.state)
        for phone, mine in ((OWNER_B, ('/candidate',)), (PHONE_B, ('/employer',))):
            self.login(phone)
            bad = []
            for rule, method, res in self.sweep(lambda r, m, a, skip=mine: '<int:' in r and not r.startswith(skip)):
                self.assertNotIn(PHONE_A[1:], res.text, rule)
                if rule not in OPEN_WITH_ID and res.status_code not in (403, 404):
                    bad.append((method, rule, res.status_code, res.text[:80]))
            self.assertFalse(bad, phone)
        self.env.invalidate_all()
        self.assertEqual(before, (self.app.stage_id, self.app.active, self.job.jabjob_state, self.reply.state))
        for rec in (self.photo, self.invite, self.label, self.qset, self.item, self.alert):
            self.assertTrue(rec.exists(), rec)
        self.assertEqual(self.invite.state, 'pending')

    def test_ids_in_the_body(self):
        """IDOR through the request body instead of the address."""
        self.login(OWNER_B)
        own = f'/employer/jobs/{self.job_b.id}'
        self.assertNotIn(PHONE_A[1:], self.raw(own + '/round2', {'applicant_ids': [self.app.id]}).text)
        self.assertNotEqual(self.raw('/employer/bulk/reject', {'applicant_ids': [self.app.id]}).json().get(
            'rejected', 0), 1)
        self.raw(own + '/questions/send', {'applicant_ids': [self.app.id]})
        self.call(f'/employer/jobs/{self.job_b.id}/question-sets/{self.qset.id}/apply', {}, 404)
        self.login(PHONE_B)
        self.assertIn(self.raw('/candidate/videos', {'kind': 'reply', 'applicant_id': self.app.id,
                                                     'question_id': self.question.id}).status_code, (400, 404))
        self.env.invalidate_all()
        self.assertEqual(self.app.jabjob_status, 'sent')

    def test_team_viewer_changes_nothing(self):
        self.login(VIEWER_A)
        reads = ('/deck', '/scorecard')
        bad = [(r, res.status_code) for r, m, res in self.sweep(
            lambda r, m, a: r.startswith('/employer/') and m != 'GET' and not r.endswith(reads))
            if res.status_code != 403]
        self.assertFalse(bad)

    def test_recruiter_is_not_owner(self):
        self.viewer_a.partner_id.jabjob_team_role = 'recruiter'
        self.login(VIEWER_A)
        for path, data in (('/employer/team/invite', {'phone': '+201099999999'}), ('/employer/plan/checkout', {}),
                           ('/employer/odoo', {}), (f'/employer/team/{self.owner_a.partner_id.id}', {'remove': True}),
                           ('/employer/verification', {'cr_number': '1'})):
            self.call(path, data, 403)

    def test_missing_csrf_header(self):
        for phone in (OWNER_A, PHONE_A):
            self.login(phone)
            for rule, method, _auth in self.routes():
                # These two are called by Paymob and by mail programs, which cannot send the header
                if method == 'GET' or rule in ('/paymob/callback', '/public/cv-invite/<string:token>/unsubscribe'):
                    continue
                res = self.raw(self.fill(rule), {}, method, headers={'X-JabJob': '0'})
                self.assertEqual((res.status_code, res.json()['error']['code']), (403, 'csrf'), rule)

    def _garbage(self, phone, prefixes):
        keys = body_keys()
        self.assertGreater(len(keys), 90)
        self.login(phone)
        bad = []
        with mute_logger('odoo.http', 'odoo.sql_db'):
            for name, value in GARBAGE.items():
                for rule, method, res in self.sweep(
                        lambda r, m, a: m != 'GET' and r.startswith(prefixes), {k: value for k in keys}):
                    # 503 is the right answer where speech to text or AI writing is not set up
                    ok = (res.status_code < 500 or res.status_code == 503 and 'error' in res.text) and (
                        res.status_code < 400 or 'error' in res.text)
                    if not ok or 'Traceback' in res.text or 'psycopg' in res.text:
                        bad.append(f'{method} {rule} {name}={res.status_code}')
        self.assertFalse(bad, '\n'.join([str(len(bad))] + bad))

    def test_broken_input_employer(self):
        self._garbage(OWNER_A, ('/employer', '/chats', '/slots'))

    def test_broken_input_candidate(self):
        self._garbage(PHONE_A, ('/candidate', '/account', '/privacy', '/push', '/inbox', '/track', '/report',
                                '/auth/lang', '/client-error', '/videos'))

    def test_broken_input_signed_out(self):
        self._garbage(None, ('/auth', '/public', '/track', '/report', '/client-error'))

    def test_broken_query(self):
        """Bad values in the address, on every list."""
        args = ('q role_id area_id city availability limit offset category_id career_level workplace years '
                'posted_within quick education_level pay_min sort employer_id lang job_id status label_id min_match '
                'min_score after days video_id ref inv age_min nationality_id').split()
        bad = []
        with mute_logger('odoo.http', 'odoo.sql_db'):
            for phone in (OWNER_A, PHONE_A, None):
                self.login(phone)
                for value in ('abc', '-1', '99999999999999', '1%27--', '%00'):
                    query = '?' + '&'.join(f'{a}={value}' for a in args)
                    for rule, method, _auth in self.routes():
                        if method != 'GET' or rule in SELF_ENDING:
                            continue
                        res = self.raw(self.fill(rule) + query)
                        if res.status_code >= 500:
                            bad.append(f'{rule} {value}')
        self.assertFalse(bad, '\n'.join([str(len(bad))] + sorted(set(bad))))

    def test_not_json(self):
        self.login(PHONE_A)
        for raw in ('{', '[1]', '"x"', '\xff'):
            res = self.raw('/candidate/profile', raw.encode('latin-1'), 'POST')
            self.assertEqual(res.status_code, 400, raw)
