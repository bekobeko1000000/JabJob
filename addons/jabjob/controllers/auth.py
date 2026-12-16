import os
import re

from odoo import fields, http
from odoo.exceptions import AccessDenied
from odoo.http import request

from ..models.catalog import (AVAILABILITY, CAREER_LEVEL, EDUCATION_LEVEL, JOB_STATUS, MILITARY_STATUS,
                              WORKPLACE)

# Nationalities offered in the profile (MENA first; anything else is "Other")
COUNTRY_CODES = ['EG', 'AE', 'SA', 'SD', 'SY', 'JO', 'LB', 'PS', 'IQ', 'YE', 'LY', 'TN', 'MA', 'DZ', 'KW',
                 'QA', 'BH', 'OM', 'PH', 'IN', 'PK', 'GB', 'US', 'FR', 'DE', 'IT', 'ES', 'RU', 'UA', 'TR']

from .common import ApiError, api, body, current_role, route
from .privacy import record_choices
from ..models.otp import normalise_phone, otp_channel, sms_resend_available


def _lang(value):
    return value if value in ('en', 'ar') else 'en'


def _me():
    role = current_role()
    if not role:
        return {'user': None}
    user = request.env.user
    data = {'user': {'id': user.id, 'name': user.name, 'phone': user.partner_id.phone or user.login,
                     'role': role, 'lang': user.partner_id.jabjob_lang or 'en',
                     'unread': request.env['jabjob.inbox'].sudo().unread_count(user),
                     'unread_chats': request.env['jabjob.message'].sudo().unread_for(user, role),
                     'photo_url': f'/api/jabjob/public/photo/{user.partner_id.id}'
                     if user.partner_id.sudo().image_128 else None}}
    cand = request.env['jabjob.candidate'].sudo().search([('user_id', '=', user.id)], limit=1)
    if role == 'employer':
        org = user.partner_id.commercial_partner_id
        data['user']['company'] = {'id': org.id, 'name': org.name, 'verified': bool(org.jabjob_verified)}
        data['user']['team_role'] = user.partner_id.jabjob_team_role_of()
        # Can switch to the candidate side without more questions?
        data['user']['other_role_ready'] = bool(cand)
    if role in ('candidate', 'employer'):
        partner = user.partner_id.sudo()
        # PDPL: consents still to give for the current policy (the app asks before anything else)
        data['user']['consent_needed'] = request.env['jabjob.consent'].sudo().missing(partner, role)
        _touch(partner)
    if role == 'candidate':
        data['user']['candidate_id'] = cand.id
        data['user']['onboarded'] = bool(cand.role_ids and cand.language_line_ids)
        data['user']['other_role_ready'] = bool(user.partner_id.parent_id)
    return data


def _touch(partner):
    """Remember the person still uses JabJob (retention rule), at most once a day."""
    now = fields.Datetime.now()
    last = partner.jabjob_last_active
    if not last or (now - last).total_seconds() > 86400 or partner.jabjob_retention_warned:
        partner.write({'jabjob_last_active': now, 'jabjob_retention_warned': False})


def _signup_choices(data, role):
    """Consents ticked on the sign-up screen. Older apps send only ``consent`` (candidates)."""
    choices = data.get('consents')
    if isinstance(choices, dict):
        return choices
    if role == 'candidate' and data.get('consent'):
        return {'terms': True, 'video': True, 'transfer': True}
    return {}


def _show_code(env, phone):
    """Show the sign-in code on screen instead of relying on SMS.

    JABJOB_OTP_DEBUG=1 (or the jabjob.otp_debug parameter) does it for everyone:
    local development only. JABJOB_OTP_TEST_PHONES, a comma-separated list of
    numbers, does it for just those numbers, so a live server can be tested on
    phones before an SMS gateway is set up without opening every account.
    """
    if os.environ.get('JABJOB_OTP_DEBUG') == '1' or \
            env['ir.config_parameter'].sudo().get_param('jabjob.otp_debug') == 'True':
        return True
    allowed = os.environ.get('JABJOB_OTP_TEST_PHONES') or \
        env['ir.config_parameter'].sudo().get_param('jabjob.otp_test_phones') or ''
    # Compare the last 9 digits, so "+20 100 123 4567", "00201001234567" and "01001234567"
    # all match: testers type their number the way they are used to.
    tail = re.sub(r'\D', '', phone or '')[-9:]
    for raw in re.split(r'[,;\n]+', allowed.strip().strip('"\'')):
        digits = re.sub(r'\D', '', raw)
        if len(digits) >= 9 and digits[-9:] == tail:
            return True
    return False


class JabjobAuth(http.Controller):

    @route('/auth/otp/request', methods=['POST'], auth='public')
    @api
    def otp_request(self):
        data = body()
        phone = normalise_phone(data.get('phone'))
        # Test numbers (JABJOB_OTP_TEST_PHONES) and local development get the code on screen
        # and no SMS; everyone else gets a real message.
        show = _show_code(request.env, phone)
        sms_ok = sms_resend_available(request.env)
        # "Send by SMS instead": only when codes normally go by WhatsApp and SMS is set up
        channel = 'sms' if data.get('channel') == 'sms' and sms_ok else otp_channel()
        phone, code = request.env['jabjob.otp'].sudo().issue(
            phone, ip=request.httprequest.remote_addr, send=not show, lang=_lang(data.get('lang')), channel=channel)
        out = {'phone': phone, 'sent': not show, 'channel': channel, 'sms_available': sms_ok and channel != 'sms',
               'resend_after': 30}
        if show:
            out['debug_code'] = code
        return out

    @route('/auth/otp/verify', methods=['POST'], auth='public')
    @api
    def otp_verify(self):
        data = body()
        phone = normalise_phone(data.get('phone'))
        code = (data.get('code') or '').strip()
        Users = request.env['res.users'].sudo().with_context(active_test=False)
        user = Users.search([('login', '=', phone)], limit=1)
        if user and not user.active:
            raise ApiError('This account is disabled.', 403, 'forbidden')
        if not user:
            role = data.get('role')
            if role not in ('candidate', 'employer'):
                # Check the code without using it up, then ask for sign-up details.
                if not request.env['jabjob.otp'].sudo().verify(phone, code, consume=False):
                    raise ApiError('Wrong or expired code.', 401, 'bad_code')
                return {'needs_signup': True, 'phone': phone}
            name = (data.get('name') or '').strip()
            if not name:
                raise ApiError('Please tell us your name.')
            if role == 'employer' and not (data.get('company_name') or '').strip() and \
                    not request.env['jabjob.team.invite'].pending_for(phone):
                raise ApiError('Please tell us your company name.')
            if not request.env['jabjob.otp'].sudo().verify(phone, code, consume=False):
                raise ApiError('Wrong or expired code.', 401, 'bad_code')
            user = request.env['res.users'].sudo().jabjob_signup(
                phone, role, name, company_name=data.get('company_name'), lang=data.get('lang'))
            ref = (data.get('ref') or '').strip()
            if ref:
                referrer = request.env['res.partner'].sudo().search([('jabjob_ref_code', '=', ref)], limit=1)
                if referrer and referrer != user.partner_id:
                    user.partner_id.sudo().jabjob_referred_by_id = referrer.id
            choices = _signup_choices(data, role)
            if choices:
                request.env['jabjob.consent'].sudo().record(
                    user.partner_id, {p: bool(v) for p, v in choices.items()}, channel='signup',
                    lang=data.get('lang') or user.partner_id.jabjob_lang, user=user,
                    ip=request.httprequest.remote_addr, user_agent=request.httprequest.headers.get('User-Agent'))
        try:
            request.session.authenticate(request.env, {'login': phone, 'type': 'jabjob_otp', 'code': code})
        except AccessDenied as exc:
            raise ApiError('Wrong or expired code.', 401, 'bad_code') from exc
        return _me()

    @route('/me', auth='public')
    @api
    def me(self):
        return _me()

    @route('/auth/role', methods=['POST'])
    @api
    def switch_role(self):
        """Use the same account on the other side: candidate <-> employer.

        One phone, one account: a recruiter can also look for a job, and anyone can try both
        sides. The first switch to employer needs a company name; the first switch to
        candidate needs the candidate's consent, as at sign-up.
        """
        data = body()
        role = data.get('role')
        current = current_role()
        if current not in ('candidate', 'employer') or role not in ('candidate', 'employer'):
            raise ApiError('Not allowed.', 403, 'forbidden')
        user = request.env.user
        partner = user.partner_id.sudo()
        if role == current:
            return _me()
        if role == 'candidate':
            Candidate = request.env['jabjob.candidate'].sudo()
            cand = Candidate.search([('user_id', '=', user.id)], limit=1)
            if not cand:
                if not data.get('consent') and not (data.get('consents') or {}).get('video'):
                    raise ApiError('Please accept the terms to use JabJob as a candidate.', 400, 'consent')
                cand = Candidate.create({'partner_id': partner.id, 'user_id': user.id})
                cand.consent_date = fields.Datetime.now()
                record_choices(partner, 'candidate', _signup_choices(data, 'candidate'), 'role_switch')
        else:
            invite = request.env['jabjob.team.invite'].pending_for(partner.phone or user.login)
            if invite and not partner.parent_id:
                invite.accept(partner)
            if not partner.parent_id:
                name = (data.get('company_name') or '').strip()
                if not name:
                    raise ApiError('Please tell us your company name.', 400, 'company_name')
                partner.parent_id = request.env['res.partner'].sudo().create(
                    {'name': name, 'is_company': True, 'jabjob_role': 'employer'})
                partner.jabjob_team_role = 'owner'
        partner.jabjob_role = role
        return _me()

    @route('/auth/delete-account', methods=['POST'])
    @api
    def delete_account(self):
        data = body()
        if data.get('confirm') != 'DELETE':
            raise ApiError('Type DELETE to confirm.')
        user = request.env.user
        request.env['jabjob.data.request'].sudo().log_done(user.partner_id, 'delete', 'Deleted in the app.')
        request.session.logout(keep_db=True)
        user.sudo().jabjob_delete_account()
        return {'ok': True}

    @route('/auth/lang', methods=['POST'], auth='user')
    @api
    def set_lang(self):
        """Language of this person's WhatsApp/SMS messages; the app keeps it in step."""
        lang = _lang(body().get('lang'))
        request.env.user.partner_id.sudo().jabjob_lang = lang
        return {'ok': True, 'lang': lang}

    @route('/auth/logout', methods=['POST'], auth='public')
    @api
    def logout(self):
        request.session.logout(keep_db=True)
        return {'ok': True}

    @route('/catalog', auth='public')
    @api
    def catalog(self):
        env = request.env
        roles = env['jabjob.role'].sudo().search([])
        # the name in the other language too, so the title picker finds "محاسب" and "Accountant" alike
        other = 'en_US' if (env.context.get('lang') or '').startswith('ar') else 'ar_001'
        alt = {r.id: r.name for r in roles.with_context(lang=other)}
        return {
            'roles': [{'id': r.id, 'name': r.name, 'alt': alt.get(r.id) if alt.get(r.id) != r.name else '',
                       'is_casting': r.is_casting, 'is_title': r.is_title,
                       'vesume_prompt': r.vesume_prompt or '', 'category_id': r.category_id.id or None,
                       'skill_ids': r.skill_ids.ids} for r in roles],
            'categories': [{'id': c.id, 'name': c.name} for c in env['jabjob.category'].sudo().search([])],
            'countries': [{'id': c.id, 'name': c.name, 'code': c.code} for c in env['res.country'].sudo().search(
                [('code', 'in', COUNTRY_CODES)])],
            'skills': [{'id': s.id, 'name': s.name} for s in env['jabjob.skill'].sudo().search([])],
            'languages': [{'id': l.id, 'name': l.name, 'code': l.code}
                          for l in env['jabjob.language'].sudo().search([])],
            'areas': [{'id': a.id, 'name': a.display_name, 'city': a.city, 'city_name': a.city_label()}
                      for a in env['jabjob.area'].sudo().search([])],
            'levels': ['basic', 'conversational', 'fluent', 'native'],
            'availability': [k for k, _l in AVAILABILITY],
            'career_levels': [k for k, _l in CAREER_LEVEL],
            'workplaces': [k for k, _l in WORKPLACE],
            'education_levels': [k for k, _l in EDUCATION_LEVEL],
            'job_statuses': [k for k, _l in JOB_STATUS],
            'military_statuses': [k for k, _l in MILITARY_STATUS],
            'experience': ['none', 'lt1', '1to3', '3plus'],
            'pay_periods': ['month', 'day', 'event'],
        }
