import json
import logging
import os

from odoo import http
from odoo.http import request

from .common import ApiError, api, body, employer_org, json_response, require_candidate, route
from ..models.billing import billing_enforced
from ..services import paymob

_logger = logging.getLogger(__name__)


def _api_base():
    domain = os.environ.get('JABJOB_API_DOMAIN')
    return f'https://{domain}' if domain else request.httprequest.host_url.rstrip('/')


def _app_base():
    return (os.environ.get('JABJOB_APP_ORIGIN') or request.httprequest.headers.get('Origin')
            or request.httprequest.host_url).rstrip('/')


class JabjobBillingApi(http.Controller):

    @route('/employer/plan')
    @api
    def plan(self):
        org = employer_org()
        Sub = request.env['jabjob.subscription'].sudo()
        sub = Sub.current(org)
        plan = Sub.plan_of(org)
        payments = request.env['jabjob.payment'].sudo().search([('employer_id', '=', org.id)], limit=20)
        ref = request.httprequest.args.get('ref')
        last = payments.filtered(lambda p: p.reference == ref)[:1] if ref else None
        return {
            'plan': plan.to_api() if plan else None,
            'until': sub.date_end.isoformat() + 'Z' if sub else None,
            'usage': Sub.usage(org),
            'bonus_unlocks': org.jabjob_bonus_unlocks,
            'enforced': billing_enforced(),
            'online_payment': paymob.configured(),
            'sales_whatsapp': ''.join(c for c in os.environ.get('JABJOB_SALES_WHATSAPP', '') if c.isdigit()) or None,
            'vat_percent': float(os.environ.get('JABJOB_VAT_PERCENT') or 0),
            'plans': [p.to_api() for p in request.env['jabjob.plan'].sudo().search(
                [] if os.environ.get('JABJOB_PAYMOB_TEST_PLAN') == '1' else [('hidden', '=', False)])],
            'payments': [p.to_api() for p in payments],
            'payment': last.to_api() if last else None,
        }

    @route('/employer/plan/checkout', methods=['POST'])
    @api
    def checkout(self):
        org = employer_org('owner')
        data = body()
        plan = request.env['jabjob.plan'].sudo().search([('code', '=', data.get('plan'))], limit=1)
        if not plan:
            raise ApiError('Choose a plan.')
        months = int(data.get('months') or 1)
        pay, url = request.env['jabjob.payment'].sudo().start_checkout(
            org, request.env.user, plan, months, _api_base(), _app_base())
        return {'reference': pay.reference, 'checkout_url': url}

    # -- featured boost for candidates (web only: app stores require their own billing in apps)
    @route('/candidate/boost')
    @api
    def boost(self):
        cand = require_candidate()
        Pay = request.env['jabjob.payment'].sudo()
        ref = request.httprequest.args.get('ref')
        last = Pay.search([('candidate_id', '=', cand.id), ('reference', '=', ref)], limit=1) if ref else None
        return {
            'offer': Pay.boost_offer(),
            'online_payment': paymob.configured(),
            'featured_until': cand.featured_until.isoformat() + 'Z' if cand.jabjob_is_featured() else None,
            'payment': last.to_api() if last else None,
        }

    @route('/candidate/boost/checkout', methods=['POST'])
    @api
    def boost_checkout(self):
        cand = require_candidate()
        pay, url = request.env['jabjob.payment'].sudo().start_boost_checkout(
            cand, request.env.user, _api_base(), _app_base())
        return {'reference': pay.reference, 'checkout_url': url}

    @http.route('/api/jabjob/paymob/callback', type='http', auth='public', methods=['POST', 'GET'], csrf=False)
    def paymob_callback(self, **kw):
        """Paymob's transaction processed callback (server to server), checked with HMAC-SHA512."""
        received = request.httprequest.args.get('hmac')
        if request.httprequest.method == 'GET':
            # Browser return (transaction response callback): show the app's plan page.
            return request.redirect(_app_base() + '/employer/plan', local=False)
        try:
            data = json.loads(request.httprequest.data or b'{}')
        except ValueError:
            return json_response({'ok': False}, 400)
        obj = data.get('obj') or {}
        if data.get('type') not in (None, 'TRANSACTION') or not obj:
            return json_response({'ok': True, 'ignored': True})
        if not paymob.verify(obj, received):
            _logger.warning('Paymob callback with a bad HMAC for order %s', (obj.get('order') or {}))
            return json_response({'ok': False}, 403)
        request.env['jabjob.payment'].sudo().handle_callback(obj)
        return json_response({'ok': True})
