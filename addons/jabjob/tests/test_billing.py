import json
import os
from unittest.mock import patch

from odoo.tests import HttpCase, TransactionCase, tagged

from ..models.billing import PlanLimit
from ..services import paymob
from .common import chat_job, make_candidate, make_employer

PAYMOB_ENV = {
    'JABJOB_PAYMOB_SECRET_KEY': 'egy_sk_test_x', 'JABJOB_PAYMOB_PUBLIC_KEY': 'egy_pk_test_x',
    'JABJOB_PAYMOB_HMAC_SECRET': 'hmacsecret', 'JABJOB_PAYMOB_INTEGRATION_IDS': '4345907, 4345908',
}


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def transaction(pay, success=True, amount=None):
    return {
        'id': 192036465, 'pending': False, 'amount_cents': amount if amount is not None else int(round(pay.amount * 100)),
        'success': success, 'is_auth': False, 'is_capture': False, 'is_standalone_payment': True,
        'is_voided': False, 'is_refunded': False, 'is_3d_secure': True, 'integration_id': 4345907,
        'has_parent_transaction': False, 'error_occured': False, 'owner': 302852, 'currency': 'EGP',
        'created_at': '2026-12-05T11:33:44.592345',
        'order': {'id': int(pay.paymob_order_id or 0), 'merchant_order_id': pay.reference},
        'source_data': {'pan': '2346', 'type': 'card', 'sub_type': 'MasterCard'},
    }


@tagged('post_install', '-at_install', 'jabjob')
class TestBilling(TransactionCase):

    def setUp(self):
        super().setUp()
        p = patch.dict(os.environ, dict(PAYMOB_ENV, JABJOB_BILLING='1'))
        p.start()
        self.addCleanup(p.stop)
        self.user, self.org = make_employer(self.env, '+201000000501', company='Nile Hotel')

    def test_hmac_matches_paymob_example(self):
        # The sample transaction from Paymob's "HMAC Transaction Callback" page gives this string.
        obj = {'amount_cents': 100000, 'created_at': '2024-06-13T11:33:44.592345', 'currency': 'EGP',
               'error_occured': False, 'has_parent_transaction': False, 'id': 192036465, 'integration_id': 4097558,
               'is_3d_secure': True, 'is_auth': False, 'is_capture': False, 'is_refunded': False,
               'is_standalone_payment': True, 'is_voided': False, 'order': {'id': 217503754}, 'owner': 302852,
               'pending': False, 'source_data': {'pan': '2346', 'sub_type': 'MasterCard', 'type': 'card'},
               'success': True}
        text = ''.join(paymob._value(obj, f) for f in paymob.HMAC_FIELDS)
        self.assertEqual(text, '1000002024-06-13T11:33:44.592345EGPfalsefalse1920364654097558truefalsefalsefalse'
                               'truefalse217503754302852false2346MasterCardcardtrue')
        self.assertTrue(paymob.verify(obj, paymob.transaction_hmac(obj, 'k'), 'k'))
        self.assertFalse(paymob.verify(obj, 'bad', 'k'))

    def test_free_plan_limits(self):
        Sub = self.env['jabjob.subscription']
        self.assertEqual(Sub.plan_of(self.org).code, 'free')
        job1, _ = chat_job(self.env, self.user, self.org, ['2 receptionists in Dubai Marina, fluent English'])
        job1.action_jabjob_publish()
        job2, _ = chat_job(self.env, self.user, self.org, ['A barista in Maadi'])
        with self.assertRaises(PlanLimit):
            job2.action_jabjob_publish()
        # Re-opening a closed job is free
        job1.action_jabjob_close()
        job1.action_jabjob_publish()
        # Three shortlists of people who did not apply, then the limit
        for i in range(3):
            _u, cand = make_candidate(self.env, f'+97150000070{i}', f'C{i}')
            self.env['jabjob.swipe'].do_swipe(job1, cand, 'right', self.user)
        _u, cand = make_candidate(self.env, '+971500000709', 'C9')
        with self.assertRaises(PlanLimit):
            self.env['jabjob.swipe'].do_swipe(job1, cand, 'right', self.user)
        # Swiping left is never limited
        self.env['jabjob.swipe'].do_swipe(job1, cand, 'left', self.user)
        # Limits off (before launch): no checks
        with patch.dict(os.environ, {'JABJOB_BILLING': '0'}):
            job2.action_jabjob_publish()

    def test_checkout_and_callback(self):
        basic = self.env.ref('jabjob.plan_basic')
        intention = {'id': 'pi_test_1', 'client_secret': 'egy_csk_test_abc', 'intention_order_id': 265715202}
        with patch.dict(os.environ, {'JABJOB_VAT_PERCENT': '14'}), \
                patch.object(paymob.urllib.request, 'urlopen', return_value=FakeResponse(intention)) as op:
            pay, url = self.env['jabjob.payment'].start_checkout(
                self.org, self.user, basic, 3, 'https://api.jabjobs.com', 'https://app.jabjobs.com')
        req = op.call_args[0][0]
        sent = json.loads(req.data)
        self.assertEqual(req.full_url, 'https://accept.paymob.com/v1/intention/')
        self.assertEqual(req.get_header('Authorization'), 'Token egy_sk_test_x')
        self.assertEqual(sent['amount'], 1687200)  # 14,800 EGP + 14% VAT, in piasters
        self.assertEqual(sent['payment_methods'], [4345907, 4345908])
        self.assertEqual(sent['special_reference'], pay.reference)
        self.assertEqual(sent['notification_url'], 'https://api.jabjobs.com/api/jabjob/paymob/callback')
        self.assertEqual(url, 'https://accept.paymob.com/unifiedcheckout/?publicKey=egy_pk_test_x&clientSecret=egy_csk_test_abc')
        self.assertEqual((pay.state, pay.paymob_order_id), ('pending', '265715202'))

        Payment = self.env['jabjob.payment']
        # Wrong amount is not accepted
        Payment.handle_callback(transaction(pay, amount=100))
        self.assertEqual(pay.state, 'failed')
        pay.state = 'pending'
        Payment.handle_callback(transaction(pay))
        self.assertEqual(pay.state, 'paid')
        sub = self.env['jabjob.subscription'].current(self.org)
        self.assertEqual(sub.plan_id, basic)
        self.assertEqual(sub.payment_id, pay)
        # Repeated callback does not add another period
        Payment.handle_callback(transaction(pay))
        self.assertEqual(self.env['jabjob.subscription'].search_count([('employer_id', '=', self.org.id)]), 1)
        # Buying the same plan again extends from the current end
        pay2 = Payment.create({'employer_id': self.org.id, 'user_id': self.user.id, 'plan_id': basic.id,
                               'months': 1, 'amount': 2800, 'currency': 'EGP', 'paymob_order_id': '1'})
        Payment.handle_callback(transaction(pay2))
        self.assertEqual(pay2.subscription_id.date_start, sub.date_end)
        # Refund ends the plan
        obj = transaction(pay2)
        obj['is_refunded'] = True
        Payment.handle_callback(obj)
        self.assertEqual(pay2.state, 'refunded')

    def test_boost_checkout_and_callback(self):
        _u, cand = make_candidate(self.env, '+201000000777', 'Mona')
        Payment = self.env['jabjob.payment']
        with self.assertRaises(Exception):
            Payment.start_boost_checkout(cand, cand.user_id, 'https://api.jabjobs.com', 'https://app.jabjobs.com')
        intention = {'id': 'pi_test_2', 'client_secret': 'egy_csk_test_b', 'intention_order_id': 77}
        with patch.dict(os.environ, {'JABJOB_BOOST_PRICE': '99', 'JABJOB_BOOST_DAYS': '30',
                                     'JABJOB_CANDIDATES_FREE': '0'}), \
                patch.object(paymob.urllib.request, 'urlopen', return_value=FakeResponse(intention)) as op:
            pay, _url = Payment.start_boost_checkout(cand, cand.user_id, 'https://api.jabjobs.com',
                                                     'https://app.jabjobs.com')
        sent = json.loads(op.call_args[0][0].data)
        self.assertEqual(sent['amount'], 9900)
        self.assertIn('/me/boost?ref=', sent['redirection_url'])
        self.assertEqual((pay.kind, pay.boost_days), ('boost', 30))
        Payment.handle_callback(transaction(pay))
        self.assertEqual(pay.state, 'paid')
        self.assertTrue(cand.jabjob_is_featured())
        obj = transaction(pay)
        obj['is_refunded'] = True
        Payment.handle_callback(obj)
        self.assertFalse(cand.jabjob_is_featured())


@tagged('post_install', '-at_install', 'jabjob')
class TestPaymobCallbackRoute(HttpCase):

    def test_callback_needs_valid_hmac(self):
        user, org = make_employer(self.env, '+201000000502', company='Cairo Clinic')
        plan = self.env.ref('jabjob.plan_starter')
        pay = self.env['jabjob.payment'].create({'employer_id': org.id, 'user_id': user.id, 'plan_id': plan.id,
                                                 'months': 1, 'amount': 1400, 'currency': 'EGP',
                                                 'paymob_order_id': '555'})
        obj = transaction(pay)
        with patch.dict(os.environ, PAYMOB_ENV):
            bad = self.url_open('/api/jabjob/paymob/callback?hmac=nope',
                                data=json.dumps({'type': 'TRANSACTION', 'obj': obj}),
                                headers={'Content-Type': 'application/json'})
            self.assertEqual(bad.status_code, 403)
            self.assertEqual(pay.state, 'pending')
            good = self.url_open('/api/jabjob/paymob/callback?hmac=' + paymob.transaction_hmac(obj, 'hmacsecret'),
                                 data=json.dumps({'type': 'TRANSACTION', 'obj': obj}),
                                 headers={'Content-Type': 'application/json'})
        self.assertEqual(good.status_code, 200, good.text)
        pay.invalidate_recordset()
        self.assertEqual(pay.state, 'paid')
