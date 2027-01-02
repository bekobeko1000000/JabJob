#!/usr/bin/env python3
"""Races against a running local stack: double taps, retries and many people at once.

    JABJOB_BILLING=1, JABJOB_VERIFY_EMPLOYERS=0, JABJOB_PAYMOB_HMAC_SECRET=qa-secret in .env, then
    docker compose up -d && python3 scripts/qa_concurrency.py

Local only: it signs up test people with codes shown on screen and reads the database container.
"""
import hashlib
import hmac
import json
import os
import random
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar

BASE = os.environ.get('BASE_URL', 'http://localhost:8080')
assert 'localhost' in BASE or '127.0.0.1' in BASE, 'local stacks only'
API = BASE + '/api/jabjob'
RUN = random.randint(10000, 99999)
results = []


class Client:
    def __init__(self):
        self.jar = CookieJar()

    def call(self, path, data=None, method=None):
        # one opener per request, sharing the session cookie: like two taps in one app
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                             urllib.request.HTTPCookieProcessor(self.jar))
        req = urllib.request.Request(API + path, data=None if data is None else json.dumps(data).encode(),
                                     method=method, headers={'Content-Type': 'application/json', 'X-JabJob': '1'})
        try:
            with opener.open(req, timeout=60) as res:
                raw, status = res.read(), res.status
        except urllib.error.HTTPError as e:
            raw, status = e.read(), e.code
        try:
            return status, json.loads(raw)
        except ValueError:
            return status, {'raw': raw[:200].decode('utf-8', 'replace')}


def sign_up(n, role, name):
    phone, c = f'+2010{RUN}{n:03d}', Client()
    code = c.call('/auth/otp/request', {'phone': phone})[1]['debug_code']
    consents = {'terms': True, 'video': True, 'transfer': True}
    status, out = c.call('/auth/otp/verify', {'phone': phone, 'code': code, 'role': role, 'name': name,
                                              'company_name': f'Race {RUN}-{n}', 'consents': consents})
    assert status == 200, out
    c.phone = phone
    return c


def candidate(n, role_id):
    c = sign_up(n, 'candidate', f'Racer {n}')
    _s, out = c.call('/candidate/videos', {'kind': 'vesume', 'role_id': role_id, 'script': 'Hello', 'consent': True})
    up = out['upload']
    url = up['url'] if up['url'].startswith('http') else BASE + up['url']
    req = urllib.request.Request(url, data=b'\x1aE\xdf\xa3' + b'0' * 2000, method=up['method'],
                                 headers={**up['headers'], 'X-JabJob': '1'})
    urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=30)
    vid = out['video']['id']
    c.call(f'/candidate/videos/{vid}/complete', {'duration': 40})
    status, out = c.call(f'/candidate/videos/{vid}/publish', {})
    assert status == 200, out
    c.id = c.call('/me')[1]['user']['candidate_id']
    return c


def employer(n):
    e = sign_up(n, 'employer', f'Boss {n}')
    _s, out = e.call('/employer/jobs/chat', {
        'message': 'I need 2 receptionists in Dubai Marina, fluent English, full time, 9000 to 11000 AED per month'})
    e.job = out['job']['id']
    status, out = e.call(f'/employer/jobs/{e.job}/publish', {})
    assert status == 200 and out['job']['state'] == 'published', out
    e.token = out['job']['share_url'].split('/')[-1]
    return e


def together(calls):
    with ThreadPoolExecutor(len(calls)) as pool:
        return [f.result() for f in [pool.submit(c) for c in calls]]


def sql(query):
    return subprocess.run(['docker', 'compose', 'exec', '-T', 'db', 'psql', '-U', 'odoo', '-d', 'jabjob', '-tAc', query],
                          capture_output=True, text=True, check=True).stdout.strip()


def check(case, name, ok, seen):
    results.append(ok)
    print(('PASS' if ok else 'FAIL'), case, name, '|', seen)


def statuses(out):
    return sorted(s for s, _ in out)


def main():
    _s, cat = Client().call('/catalog')
    role = next(r['id'] for r in cat['roles'] if 'receptionist' in r['name'].lower())
    with ThreadPoolExecutor(4) as pool:
        boss, boss2 = pool.map(employer, (900, 901))
        people = list(pool.map(lambda n: candidate(n, role), range(7)))

    swipe = f'/employer/jobs/{boss.job}/swipe'
    used = lambda e: e.call('/employer/plan')[1]['usage']['unlocks']
    out = together([lambda: boss.call(swipe, {'candidate_id': people[0].id, 'direction': 'right'})] * 8)
    rows = sql(f'select count(*) from hr_applicant where job_id={boss.job} and jabjob_candidate_id={people[0].id}')
    check('RACE-01', '8 taps on one unlock charge once', used(boss) == 1 and rows == '1' and max(statuses(out)) < 500,
          f'usage={used(boss)} applications={rows} statuses={statuses(out)}')

    swipe2 = f'/employer/jobs/{boss2.job}/swipe'
    out = together([lambda p=p: boss2.call(swipe2, {'candidate_id': p.id, 'direction': 'right'}) for p in people])
    limit = boss2.call('/employer/plan')[1]
    allowed = limit['plan']['unlocks_per_month']
    check('RACE-02', f'7 different unlocks at once stay within the plan ({allowed})',
          used(boss2) == allowed and statuses(out).count(200) == allowed, f'usage={used(boss2)} statuses={statuses(out)}')

    out = together([lambda: boss.call(f'/employer/jobs/{boss.job}/undo', {})] * 6)
    check('RACE-03', 'one undo per unlock', statuses(out).count(200) == 1 and used(boss) == 0,
          f'usage={used(boss)} statuses={statuses(out)}')

    a = people[1]
    out = together([lambda: a.call('/candidate/apply', {'share_token': boss.token})] * 8)
    rows = sql(f'select count(*) from hr_applicant where job_id={boss.job} and jabjob_candidate_id={a.id}')
    check('RACE-04', '8 taps on apply make one application', rows == '1' and max(statuses(out)) < 500,
          f'applications={rows} statuses={statuses(out)}')

    b = people[2]
    b.call('/candidate/apply', {'share_token': boss.token})
    day = sql("select to_char(now() + interval '3 days', 'YYYY-MM-DD')")
    boss.call(f'/employer/jobs/{boss.job}/slots', {'slots': [{'start': f'{day} 10:00:00'}]})
    apps = boss.call(f'/employer/jobs/{boss.job}/applicants')[1]['applicants']
    for p in apps:
        boss.call(f"/employer/applicants/{p['id']}/move", {'to': 'shortlisted'})
        boss.call(f"/employer/applicants/{p['id']}/move", {'to': 'round2'})
    slot = sql(f'select id from jabjob_slot where job_id={boss.job} limit 1')
    mine = [(c, c.call('/candidate/applications')[1]['applications'][0]['id']) for c in (a, b)]
    out = together([lambda c=c, i=i: c.call(f'/candidate/applications/{i}/book', {'slot_id': int(slot)})
                    for c, i in mine for _ in range(3)])
    owner = sql(f'select applicant_id from jabjob_slot where id={slot}')
    winners = {i for (_c, i), (st, _o) in zip([m for m in mine for _ in range(3)], out) if st == 200}
    check('RACE-05', 'one interview time, one candidate', owner and len(winners) == 1 and max(statuses(out)) < 500,
          f'slot holder={owner} told booked={winners} statuses={statuses(out)}')

    phone = f'+2010{RUN}800'
    code = Client().call('/auth/otp/request', {'phone': phone})[1]['debug_code']
    out = together([lambda: Client().call('/auth/otp/verify', {
        'phone': phone, 'code': code, 'role': 'candidate', 'name': 'Twin', 'consent': True})] * 5)
    rows = sql(f"select count(*) from res_partner where phone='{phone}'")
    check('RACE-06', 'double sign-up makes one account', rows == '1' and max(statuses(out)) < 500,
          f'people={rows} statuses={statuses(out)}')

    secret = os.environ.get('JABJOB_PAYMOB_HMAC_SECRET', 'qa-secret')
    org = sql(f'select employer_id from hr_job where id={boss.job}')
    ref = f'JJ-race{RUN}'
    sql("insert into jabjob_payment (reference, kind, employer_id, plan_id, months, amount, currency, state) select "
        f"'{ref}', 'plan', {org}, id, 1, price_month, currency, 'pending' from jabjob_plan where code='basic'")
    cents = int(float(sql(f"select amount from jabjob_payment where reference='{ref}'")) * 100)
    obj = {'amount_cents': cents, 'created_at': '2027-01-01T00:00:00', 'currency': 'EGP', 'error_occured': False,
           'has_parent_transaction': False, 'id': RUN, 'integration_id': 1, 'is_3d_secure': True, 'is_auth': False,
           'is_capture': False, 'is_refunded': False, 'is_standalone_payment': True, 'is_voided': False,
           'order': {'id': RUN, 'merchant_order_id': ref}, 'owner': 1, 'pending': False, 'success': True,
           'source_data': {'pan': '2346', 'sub_type': 'MasterCard', 'type': 'card'}}
    text = f'{cents}2027-01-01T00:00:00EGPfalsefalse{RUN}1truefalsefalsefalsetruefalse{RUN}1false2346MasterCardcardtrue'
    sig = hmac.new(secret.encode(), text.encode(), hashlib.sha512).hexdigest()
    out = together([lambda: Client().call('/paymob/callback?hmac=' + sig, {'type': 'TRANSACTION', 'obj': obj})] * 6)
    rows = sql(f'select count(*) from jabjob_subscription where employer_id={org}')
    check('RACE-07', '6 copies of one payment give one plan', rows == '1' and max(statuses(out)) < 500,
          f'plans={rows} statuses={statuses(out)}')
    return 0 if all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
