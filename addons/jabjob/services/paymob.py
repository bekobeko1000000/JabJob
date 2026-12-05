"""Paymob card and wallet payments (Intention API + Unified Checkout).

Settings come from environment variables (deploy/.env), never from the database:

==============================  ==========================================================
JABJOB_PAYMOB_SECRET_KEY        Developers > API keys > Secret key (egy_sk_live_...)
JABJOB_PAYMOB_PUBLIC_KEY        Developers > API keys > Public key (egy_pk_live_...)
JABJOB_PAYMOB_HMAC_SECRET       Developers > API keys > HMAC secret
JABJOB_PAYMOB_INTEGRATION_IDS   Developers > Payment integrations: the ids to offer, comma
                                separated (e.g. card and mobile wallet integrations)
JABJOB_PAYMOB_BASE_URL          default https://accept.paymob.com (UAE: https://uae.paymob.com)
==============================  ==========================================================

Flow: the server creates an intention (amount, items, billing data, our reference and the
callback addresses), the employer pays on Paymob's hosted checkout, Paymob POSTs the
transaction to our callback (verified with HMAC-SHA512), and only then is the plan switched on.
"""
import hashlib
import hmac
import json
import os
import urllib.error
import urllib.parse
import urllib.request


class PaymobError(Exception):
    pass


def _env(name, default=None):
    return (os.environ.get('JABJOB_PAYMOB_' + name) or default or '').strip()


def configured():
    return bool(_env('SECRET_KEY') and _env('PUBLIC_KEY') and _env('HMAC_SECRET') and _env('INTEGRATION_IDS'))


def base_url():
    return _env('BASE_URL', 'https://accept.paymob.com').rstrip('/')


def integration_ids():
    out = []
    for part in _env('INTEGRATION_IDS').replace(';', ',').split(','):
        part = part.strip()
        if part:
            out.append(int(part) if part.isdigit() else part)
    return out


def create_intention(amount_cents, currency, items, billing, reference, notification_url, redirection_url,
                     extras=None):
    """Create a payment intention; returns Paymob's JSON (client_secret, intention_order_id, id)."""
    if not configured():
        raise PaymobError('Payments are not set up yet.')
    payload = {
        'amount': int(amount_cents),
        'currency': currency,
        'payment_methods': integration_ids(),
        'items': items,
        'billing_data': billing,
        'special_reference': reference,
        'notification_url': notification_url,
        'redirection_url': redirection_url,
        'extras': extras or {},
    }
    req = urllib.request.Request(base_url() + '/v1/intention/', data=json.dumps(payload).encode(), method='POST',
                                 headers={'Authorization': 'Token ' + _env('SECRET_KEY'),
                                          'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=20) as res:  # noqa: S310 - fixed Paymob host
            data = json.loads(res.read() or b'{}')
    except urllib.error.HTTPError as e:
        detail = e.read()[:400].decode('utf-8', 'replace')
        raise PaymobError(f'Paymob refused the payment ({e.code}): {detail}') from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise PaymobError(f'Could not reach Paymob: {e}') from None
    if not data.get('client_secret'):
        raise PaymobError('Paymob did not return a checkout reference.')
    return data


def checkout_url(client_secret):
    return base_url() + '/unifiedcheckout/?' + urllib.parse.urlencode(
        {'publicKey': _env('PUBLIC_KEY'), 'clientSecret': client_secret})


# Field order of the transaction HMAC (Paymob docs: "HMAC Transaction Callback").
HMAC_FIELDS = [
    'amount_cents', 'created_at', 'currency', 'error_occured', 'has_parent_transaction', 'id',
    'integration_id', 'is_3d_secure', 'is_auth', 'is_capture', 'is_refunded', 'is_standalone_payment',
    'is_voided', 'order.id', 'owner', 'pending', 'source_data.pan', 'source_data.sub_type',
    'source_data.type', 'success',
]


def _value(obj, path):
    cur = obj
    for part in path.split('.'):
        if not isinstance(cur, dict):
            return ''
        cur = cur.get(part)
    if isinstance(cur, bool):
        return 'true' if cur else 'false'
    if cur is None:
        return ''
    return str(cur)


def transaction_hmac(obj, secret=None):
    """HMAC-SHA512 of a transaction object (the "obj" of a processed callback)."""
    secret = secret or _env('HMAC_SECRET')
    if not isinstance(obj.get('order'), dict):
        obj = dict(obj, order={'id': obj.get('order')})
    text = ''.join(_value(obj, f) for f in HMAC_FIELDS)
    return hmac.new(secret.encode(), text.encode(), hashlib.sha512).hexdigest()


def verify(obj, received, secret=None):
    secret = secret or _env('HMAC_SECRET')
    if not secret or not received:
        return False
    return hmac.compare_digest(transaction_hmac(obj, secret), str(received).lower())
