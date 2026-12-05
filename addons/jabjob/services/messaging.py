"""WhatsApp and SMS sending through pluggable gateways.

Each channel has its own gateway, chosen in settings. Settings come from
environment variables first, then system parameters (like storage):

===========================  ================================  ==========================
Env var                      System parameter                  Meaning
===========================  ================================  ==========================
JABJOB_WHATSAPP_GATEWAY      jabjob.whatsapp_gateway           log | twilio | meta | webhook
JABJOB_SMS_GATEWAY           jabjob.sms_gateway                log | twilio | webhook
JABJOB_MESSAGE_GATEWAY       jabjob.message_gateway            default for both (``log``)
JABJOB_SMS_FALLBACK          jabjob.sms_fallback               ``1``: if WhatsApp fails, send by SMS
JABJOB_TWILIO_ACCOUNT_SID    jabjob.twilio_account_sid
JABJOB_TWILIO_AUTH_TOKEN     jabjob.twilio_auth_token
JABJOB_TWILIO_SMS_FROM       jabjob.twilio_sms_from            number or alphanumeric sender id
JABJOB_TWILIO_WHATSAPP_FROM  jabjob.twilio_whatsapp_from       e.g. +14155238886
JABJOB_META_TOKEN            jabjob.meta_token                 WhatsApp Cloud API access token
JABJOB_META_PHONE_ID         jabjob.meta_phone_id              WhatsApp business phone number id
JABJOB_META_API_VERSION      jabjob.meta_api_version           default v21.0
JABJOB_WEBHOOK_URL           jabjob.webhook_url                your adapter for a local SMS provider
JABJOB_WEBHOOK_TOKEN         jabjob.webhook_token              sent as a Bearer token
===========================  ================================  ==========================

Gateways:

* ``log`` (default, the dev stub): nothing leaves the server. The message is
  stored in the outbox and written to the server log.
* ``twilio``: SMS and WhatsApp through Twilio's Messages API.
* ``meta``: WhatsApp Cloud API. Note: WhatsApp only allows free-text messages
  within 24 hours of the person writing to you; outside that window Meta
  requires a pre-approved template. Approve templates for each message kind
  before launch, or use Twilio or SMS for business-initiated messages.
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


def gateway_for(env, channel):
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


def send_meta(env, channel, to, body, kind, msg_id):
    if channel != 'whatsapp':
        raise GatewayError('The meta gateway only sends WhatsApp messages.')
    token, phone_id = _need(env, 'meta_token', 'meta_phone_id')
    version = setting(env, 'meta_api_version', 'v21.0')
    payload = {'messaging_product': 'whatsapp', 'to': to.lstrip('+'), 'type': 'text',
               'text': {'body': body, 'preview_url': False}}
    out = _post(f'https://graph.facebook.com/{version}/{phone_id}/messages', json.dumps(payload).encode(), {
        'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
    return ((out.get('messages') or [{}])[0]).get('id', '')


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
    'webhook': send_webhook,
}


def send(env, channel, to, body, kind=None, msg_id=None):
    """Send one message. Returns (gateway name, provider id). Raises GatewayError."""
    if not to:
        raise GatewayError('No phone number.')
    name = gateway_for(env, channel)
    fn = GATEWAYS.get(name)
    if not fn:
        raise GatewayError(f'Unknown {channel} gateway "{name}".')
    return name, fn(env, channel, to, body, kind, msg_id)
