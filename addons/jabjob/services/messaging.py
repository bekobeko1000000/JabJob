"""WhatsApp and SMS sending through pluggable gateways.

Each channel has its own gateway, chosen in settings. Settings come from
environment variables first, then system parameters (like storage):

===========================  ================================  ==========================
Env var                      System parameter                  Meaning
===========================  ================================  ==========================
JABJOB_WHATSAPP_GATEWAY      jabjob.whatsapp_gateway           log | twilio | meta | wapilot | webhook
JABJOB_SMS_GATEWAY           jabjob.sms_gateway                log | twilio | smsmisr | webhook
JABJOB_OTP_CHANNEL           (env only)                        sms (default) or whatsapp: how sign-in codes go
JABJOB_OTP_WHATSAPP_GATEWAY  jabjob.otp_whatsapp_gateway       gateway for WhatsApp sign-in codes only, e.g.
                                                               meta while other messages stay on wapilot
JABJOB_MESSAGE_GATEWAY       jabjob.message_gateway            default for both (``log``)
JABJOB_SMS_FALLBACK          jabjob.sms_fallback               ``1``: if WhatsApp fails, send by SMS
JABJOB_TWILIO_ACCOUNT_SID    jabjob.twilio_account_sid
JABJOB_TWILIO_AUTH_TOKEN     jabjob.twilio_auth_token
JABJOB_TWILIO_SMS_FROM       jabjob.twilio_sms_from            number or alphanumeric sender id
JABJOB_TWILIO_WHATSAPP_FROM  jabjob.twilio_whatsapp_from       e.g. +14155238886
JABJOB_META_TOKEN            jabjob.meta_token                 WhatsApp Cloud API access token
JABJOB_META_PHONE_ID         jabjob.meta_phone_id              WhatsApp business phone number id
JABJOB_META_API_VERSION      jabjob.meta_api_version           default v21.0
JABJOB_META_OTP_TEMPLATE     jabjob.meta_otp_template          approved AUTHENTICATION template (copy-code button)
JABJOB_META_OTP_LANG         jabjob.meta_otp_lang              its language code, default en_US
JABJOB_SMSMISR_USERNAME      jabjob.smsmisr_username           SMS Misr API username
JABJOB_SMSMISR_PASSWORD      jabjob.smsmisr_password           SMS Misr API password
JABJOB_SMSMISR_SENDER        jabjob.smsmisr_sender             sender token from the SMS Misr dashboard
JABJOB_SMSMISR_OTP_TEMPLATE  jabjob.smsmisr_otp_template       OTP template token (codes then use the OTP API)
JABJOB_SMSMISR_ENV           jabjob.smsmisr_env                1 live (default), 2 test
JABJOB_WAPILOT_TOKEN         jabjob.wapilot_token              WaPilot API token (Settings > API tokens)
JABJOB_WAPILOT_INSTANCE      jabjob.wapilot_instance           instance unique name, e.g. from the Instances page
JABJOB_WAPILOT_MODE          jabjob.wapilot_mode               qr (linked phone, default) or official (Meta API)
JABJOB_WAPILOT_OTP_TEMPLATE  jabjob.wapilot_otp_template       official mode: approved AUTHENTICATION template
JABJOB_WAPILOT_OTP_LANG      jabjob.wapilot_otp_lang           its language code, default en_US
JABJOB_WEBHOOK_URL           jabjob.webhook_url                your adapter for a local SMS provider
JABJOB_WEBHOOK_TOKEN         jabjob.webhook_token              sent as a Bearer token
===========================  ================================  ==========================

Gateways:

* ``log`` (default, the dev stub): nothing leaves the server. The message is
  stored in the outbox and written to the server log.
* ``twilio``: SMS and WhatsApp through Twilio's Messages API.
* ``meta``: WhatsApp Cloud API, straight from Meta. Sign-in codes go through the
  approved AUTHENTICATION template (``JABJOB_META_OTP_TEMPLATE``, copy-code button).
  Other texts are free-form, which WhatsApp only allows within 24 hours of the
  person writing to you; outside that window they fail (and go by SMS when
  ``JABJOB_SMS_FALLBACK=1``).
* ``smsmisr``: SMS through SMS Misr (smsmisr.com), an Egyptian aggregator with
  registered sender names. Sign-in codes use its OTP API when an OTP template is set.
* ``wapilot``: WhatsApp through WaPilot (wapilot.net) API v2. ``qr`` instances send
  any text. ``official`` instances follow Meta's rules: sign-in codes go through the
  approved authentication template (``send-otp``), other texts only reach people who
  wrote to you in the last 24 hours. WaPilot queues messages: the id returned means
  accepted, not yet delivered.
* ``webhook``: POSTs ``{"channel", "to", "body", "kind", "id"}`` as JSON to a
  URL you run, to plug in local providers (e.g. Egyptian SMS aggregators)
  without changing this module.

A gateway returns the provider's message id, or raises GatewayError.
"""
import base64
import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request

_logger = logging.getLogger(__name__)

TIMEOUT = 10


class GatewayError(Exception):
    pass


def setting(env, name, default=None):
    value = os.environ.get('JABJOB_' + name.upper())
    if value:
        return value
    return env['ir.config_parameter'].sudo().get_param('jabjob.' + name, default)


def gateway_for(env, channel, kind=None):
    if kind == 'otp' and channel == 'whatsapp' and setting(env, 'otp_whatsapp_gateway'):
        return setting(env, 'otp_whatsapp_gateway').strip().lower()
    return (setting(env, channel + '_gateway') or setting(env, 'message_gateway') or 'log').strip().lower()


def _post(url, data, headers):
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
            raw = res.read()
    except urllib.error.HTTPError as e:
        detail = e.read()[:300].decode('utf-8', 'replace')
        raise GatewayError(f'HTTP {e.code}: {detail}') from None
    except (urllib.error.URLError, OSError) as e:
        raise GatewayError(f'Connection failed: {e}') from None
    try:
        return json.loads(raw or b'{}')
    except ValueError:
        return {}


def _need(env, *names):
    values = [setting(env, n) for n in names]
    missing = [('JABJOB_' + n.upper()) for n, v in zip(names, values) if not v]
    if missing:
        raise GatewayError('Missing settings: ' + ', '.join(missing))
    return values


def send_log(env, channel, to, body, kind, msg_id):
    _logger.info('[JabJob %s to %s] %s', channel, to, body)
    return 'log-%s' % msg_id


def send_twilio(env, channel, to, body, kind, msg_id):
    sid, token = _need(env, 'twilio_account_sid', 'twilio_auth_token')
    if channel == 'whatsapp':
        (sender,) = _need(env, 'twilio_whatsapp_from')
        sender, to = 'whatsapp:' + sender, 'whatsapp:' + to
    else:
        (sender,) = _need(env, 'twilio_sms_from')
    data = urllib.parse.urlencode({'From': sender, 'To': to, 'Body': body}).encode()
    auth = base64.b64encode(f'{sid}:{token}'.encode()).decode()
    out = _post(f'https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json', data, {
        'Authorization': 'Basic ' + auth, 'Content-Type': 'application/x-www-form-urlencoded'})
    return out.get('sid') or ''


def send_meta(env, channel, to, body, kind, msg_id, secret=None):
    if channel != 'whatsapp':
        raise GatewayError('The meta gateway only sends WhatsApp messages.')
    token, phone_id = _need(env, 'meta_token', 'meta_phone_id')
    version = setting(env, 'meta_api_version', 'v21.0')
    template = setting(env, 'meta_otp_template')
    if kind == 'otp' and secret and template:
        # Authentication template: the code fills the body and the copy-code button.
        payload = {'messaging_product': 'whatsapp', 'to': to.lstrip('+'), 'type': 'template', 'template': {
            'name': template, 'language': {'code': setting(env, 'meta_otp_lang') or 'en_US'},
            'components': [
                {'type': 'body', 'parameters': [{'type': 'text', 'text': secret}]},
                {'type': 'button', 'sub_type': 'url', 'index': '0',
                 'parameters': [{'type': 'text', 'text': secret}]},
            ]}}
    else:
        payload = {'messaging_product': 'whatsapp', 'to': to.lstrip('+'), 'type': 'text',
                   'text': {'body': body, 'preview_url': False}}
    out = _post(f'https://graph.facebook.com/{version}/{phone_id}/messages', json.dumps(payload).encode(), {
        'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
    return ((out.get('messages') or [{}])[0]).get('id', '')


def send_wapilot(env, channel, to, body, kind, msg_id, secret=None):
    if channel != 'whatsapp':
        raise GatewayError('The wapilot gateway only sends WhatsApp messages.')
    token, instance = _need(env, 'wapilot_token', 'wapilot_instance')
    base = (setting(env, 'wapilot_base') or 'https://api.wapilot.net/api/v2').rstrip('/')
    mode = (setting(env, 'wapilot_mode') or 'qr').strip().lower()
    digits = ''.join(ch for ch in to if ch.isdigit())
    inst = urllib.parse.quote(instance, safe='')
    headers = {'token': token, 'Content-Type': 'application/json', 'Accept': 'application/json'}
    if msg_id:
        headers['Idempotency-Key'] = f'jabjob-{msg_id}'
    if mode == 'official':
        template = setting(env, 'wapilot_otp_template')
        if kind == 'otp' and secret and template:
            url = f'{base}/official/{inst}/send-otp'
            payload = {'chat_id': digits, 'otp': secret, 'template': {
                'name': template, 'language': {'code': setting(env, 'wapilot_otp_lang') or 'en_US'}}}
        else:
            url = f'{base}/official/{inst}/send-message'
            payload = {'chat_id': digits, 'text': body}
    else:
        url = f'{base}/{inst}/send-message'
        payload = {'chat_id': digits + '@c.us', 'text': body}
    if kind == 'otp':
        payload['priority'] = 0  # sign-in codes first (lower number = sooner, default 5)
    out = _post(url, json.dumps(payload).encode(), headers)
    if out.get('success') is False:
        raise GatewayError(out.get('message') or out.get('code') or 'WaPilot refused the message')
    return str(out.get('message_id') or '')


SMSMISR_OK = {'1901', '4901'}  # SMS API and OTP API success codes


def send_smsmisr(env, channel, to, body, kind, msg_id, secret=None):
    if channel != 'sms':
        raise GatewayError('The smsmisr gateway only sends SMS.')
    user, password, sender = _need(env, 'smsmisr_username', 'smsmisr_password', 'smsmisr_sender')
    params = {'environment': setting(env, 'smsmisr_env') or '1', 'username': user, 'password': password,
              'sender': sender, 'mobile': ''.join(ch for ch in to if ch.isdigit())}
    template = setting(env, 'smsmisr_otp_template')
    if kind == 'otp' and secret and template:
        url = 'https://smsmisr.com/api/OTP/'
        params.update(template=template, otp=secret)
    else:
        url = 'https://smsmisr.com/api/SMS/'
        # 1 = English, 2 = Arabic (sent as Unicode)
        arabic = any('\u0600' <= ch <= '\u06ff' for ch in body)
        params.update(language='2' if arabic else '1', message=body)
    # SMS Misr takes its parameters in the query string of a POST (see its API docs)
    out = _post(url + '?' + urllib.parse.urlencode(params), b'', {'Accept': 'application/json'})
    code = str(out.get('code') or out.get('Code') or '')
    if code not in SMSMISR_OK:
        raise GatewayError(f'SMS Misr refused the message (code {code or "?"})')
    return str(out.get('SMSID') or out.get('smsid') or code)


def send_webhook(env, channel, to, body, kind, msg_id):
    (url,) = _need(env, 'webhook_url')
    headers = {'Content-Type': 'application/json'}
    token = setting(env, 'webhook_token')
    if token:
        headers['Authorization'] = 'Bearer ' + token
    payload = {'channel': channel, 'to': to, 'body': body, 'kind': kind, 'id': msg_id}
    out = _post(url, json.dumps(payload).encode(), headers)
    return str(out.get('id') or '')


GATEWAYS = {
    'log': send_log,
    'stub': send_log,
    'twilio': send_twilio,
    'meta': send_meta,
    'wapilot': send_wapilot,
    'smsmisr': send_smsmisr,
    'webhook': send_webhook,
}

NEEDS_SECRET = {'wapilot', 'meta', 'smsmisr'}


def can_send(env, channel):
    """True when a real gateway (not the log stub) is set up for this channel."""
    return gateway_for(env, channel) not in ('log', 'stub')


def send(env, channel, to, body, kind=None, msg_id=None, secret=None):
    """Send one message. Returns (gateway name, provider id). Raises GatewayError."""
    if not to:
        raise GatewayError('No phone number.')
    name = gateway_for(env, channel, kind)
    fn = GATEWAYS.get(name)
    if not fn:
        raise GatewayError(f'Unknown {channel} gateway "{name}".')
    if name in NEEDS_SECRET:
        return name, fn(env, channel, to, body, kind, msg_id, secret=secret)
    return name, fn(env, channel, to, body, kind, msg_id)
