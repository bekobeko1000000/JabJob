"""Push notifications to the installed app.

Android goes through Firebase Cloud Messaging (HTTP v1), iPhone straight to
Apple (APNs, HTTP/2). Both are optional: with nothing configured, messages go
out on WhatsApp/SMS only, as before.

Settings (deploy/.env):

    JABJOB_FCM_CREDENTIALS   Firebase service account JSON, or a path to it
    JABJOB_APNS_KEY          Apple push key (.p8 contents), or a path to it
    JABJOB_APNS_KEY_ID       its Key ID
    JABJOB_APNS_TEAM_ID      Apple Team ID
    JABJOB_APNS_TOPIC        app id, default com.jabjob.app
    JABJOB_APNS_SANDBOX      1 for development builds from Xcode
"""
import base64
import json
import logging
import os
import threading
import time

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, utils

_logger = logging.getLogger(__name__)
_lock = threading.Lock()
_cache = {}
TIMEOUT = 10


class InvalidToken(Exception):
    """The phone uninstalled the app or the token expired: stop using it."""


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def _read(value):
    value = (value or '').strip()
    if value and not value.startswith(('{', '-----')) and os.path.isfile(value):
        with open(value) as fh:
            return fh.read()
    # a .p8 key pasted on one line in .env, with \n for the line breaks
    return value if value.startswith('{') else value.replace('\\n', '\n')


def fcm_configured():
    return bool(os.environ.get('JABJOB_FCM_CREDENTIALS'))


def apns_configured():
    return all(os.environ.get(k) for k in ('JABJOB_APNS_KEY', 'JABJOB_APNS_KEY_ID', 'JABJOB_APNS_TEAM_ID'))


def configured(platform):
    return fcm_configured() if platform == 'android' else apns_configured()


# -- Firebase (Android) ------------------------------------------------------
def _fcm_creds():
    return json.loads(_read(os.environ['JABJOB_FCM_CREDENTIALS']))


def _fcm_access_token(creds):
    with _lock:
        hit = _cache.get('fcm')
        if hit and hit[1] > time.time() + 300:
            return hit[0]
    now = int(time.time())
    header = _b64(json.dumps({'alg': 'RS256', 'typ': 'JWT'}).encode())
    claims = _b64(json.dumps({
        'iss': creds['client_email'], 'aud': creds.get('token_uri', 'https://oauth2.googleapis.com/token'),
        'scope': 'https://www.googleapis.com/auth/firebase.messaging', 'iat': now, 'exp': now + 3600,
    }).encode())
    key = serialization.load_pem_private_key(creds['private_key'].encode(), password=None)
    sig = key.sign(f'{header}.{claims}'.encode(), padding.PKCS1v15(), hashes.SHA256())
    res = requests.post(creds.get('token_uri', 'https://oauth2.googleapis.com/token'), timeout=TIMEOUT, data={
        'grant_type': 'urn:ietf:params:oauth:grant-type:jwt-bearer',
        'assertion': f'{header}.{claims}.{_b64(sig)}',
    })
    res.raise_for_status()
    out = res.json()
    with _lock:
        _cache['fcm'] = (out['access_token'], time.time() + int(out.get('expires_in', 3600)))
    return out['access_token']


def send_fcm(token, title, body, data=None):
    creds = _fcm_creds()
    res = requests.post(
        f'https://fcm.googleapis.com/v1/projects/{creds["project_id"]}/messages:send',
        headers={'Authorization': f'Bearer {_fcm_access_token(creds)}'}, timeout=TIMEOUT,
        json={'message': {
            'token': token,
            'notification': {'title': title, 'body': body},
            'data': {k: str(v) for k, v in (data or {}).items()},
            'android': {'priority': 'high', 'notification': {'sound': 'default'}},
        }})
    if res.status_code == 404 or (res.status_code == 400 and 'registration token' in res.text.lower()):
        raise InvalidToken(res.text[:200])
    if res.status_code >= 300:
        raise RuntimeError(f'FCM {res.status_code}: {res.text[:300]}')
    return res.json().get('name')


# -- Apple (iPhone) ----------------------------------------------------------
def _apns_jwt():
    with _lock:
        hit = _cache.get('apns')
        if hit and hit[1] > time.time():
            return hit[0]
    header = _b64(json.dumps({'alg': 'ES256', 'kid': os.environ['JABJOB_APNS_KEY_ID']}).encode())
    claims = _b64(json.dumps({'iss': os.environ['JABJOB_APNS_TEAM_ID'], 'iat': int(time.time())}).encode())
    key = serialization.load_pem_private_key(_read(os.environ['JABJOB_APNS_KEY']).encode(), password=None)
    der = key.sign(f'{header}.{claims}'.encode(), ec.ECDSA(hashes.SHA256()))
    r, s = utils.decode_dss_signature(der)
    token = f'{header}.{claims}.{_b64(r.to_bytes(32, "big") + s.to_bytes(32, "big"))}'
    with _lock:
        _cache['apns'] = (token, time.time() + 40 * 60)  # Apple accepts tokens up to an hour old
    return token


def send_apns(token, title, body, data=None):
    import httpx  # HTTP/2, installed in the odoo image
    host = 'api.sandbox.push.apple.com' if os.environ.get('JABJOB_APNS_SANDBOX') in ('1', 'true') \
        else 'api.push.apple.com'
    payload = {'aps': {'alert': {'title': title, 'body': body}, 'sound': 'default'}, **(data or {})}
    with httpx.Client(http2=True, timeout=TIMEOUT) as client:
        res = client.post(f'https://{host}/3/device/{token}', json=payload, headers={
            'authorization': f'bearer {_apns_jwt()}',
            'apns-topic': os.environ.get('JABJOB_APNS_TOPIC') or 'com.jabjob.app',
            'apns-push-type': 'alert',
            'apns-priority': '10',
        })
    if res.status_code == 410 or (res.status_code == 400 and 'BadDeviceToken' in res.text):
        raise InvalidToken(res.text[:200])
    if res.status_code >= 300:
        raise RuntimeError(f'APNs {res.status_code}: {res.text[:300]}')
    return res.headers.get('apns-id')


def send(platform, token, title, body, data=None):
    if platform == 'android':
        return send_fcm(token, title, body, data)
    if platform == 'ios':
        return send_apns(token, title, body, data)
    raise ValueError(platform)
