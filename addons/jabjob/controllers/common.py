"""Shared helpers for the JabJob JSON API.

All endpoints live under /api/jabjob/, take and return JSON, and use the
Odoo session cookie. Portal users have no direct model access: each
endpoint loads records with sudo() and checks ownership itself, through
the helpers below.

Mutating requests must send the header ``X-JabJob: 1``. Browsers cannot add
custom headers to cross-site form posts, so this blocks CSRF while keeping
the API simple for the single-page app.
"""
import functools
import json
import base64
import logging

import psycopg2
from werkzeug.exceptions import Forbidden, NotFound

from odoo import http
from odoo.exceptions import AccessDenied, AccessError, UserError, ValidationError
from odoo.http import request

from ..models.billing import PlanLimit

_logger = logging.getLogger(__name__)

PREFIX = '/api/jabjob'
BAD_VALUE = {'error': {'code': 'bad_request', 'message': 'Something in this request is not valid. '
                                                            'Check what you entered and try again.'}}


class ApiError(Exception):
    def __init__(self, message, status=400, code='bad_request'):
        super().__init__(message)
        self.status = status
        self.code = code


def json_response(data, status=200):
    return request.make_json_response(data, status=status)


def body():
    if not request.httprequest.data:
        return {}
    try:
        data = json.loads(request.httprequest.data)
    except ValueError as exc:
        raise ApiError('Invalid JSON body.') from exc
    if not isinstance(data, dict):
        raise ApiError('JSON body must be an object.')
    return data


def reader_lang():
    """'ar_001' when the app is used in Arabic, else None. The app sends ``?jjlang=``;
    signed-in people also have a saved language."""
    lang = request.httprequest.args.get('jjlang')
    if lang not in ('en', 'ar') and not request.env.user._is_public():
        lang = request.env.user.partner_id.sudo().jabjob_lang
    return 'ar_001' if lang == 'ar' else None


def _set_reader_lang():
    """Read catalogue names (roles, skills, areas, plans, hints) in the app's language.

    Only for reads: writes in another language would store a translation instead of the
    value itself. Read-only POST endpoints (the deck) apply reader_lang() themselves.
    """
    if request.httprequest.method in ('GET', 'HEAD') and reader_lang():
        request.update_context(lang=reader_lang())


def api(func):
    """Wrap an endpoint: CSRF header check, JSON errors."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            if request.httprequest.method not in ('GET', 'HEAD', 'OPTIONS') and \
                    request.httprequest.headers.get('X-JabJob') != '1':
                raise ApiError('Missing X-JabJob header.', 403, 'csrf')
            _set_reader_lang()
            result = func(*args, **kwargs)
            request.env.flush_all()  # write now, so a value the database refuses is answered below
            if isinstance(result, (dict, list)):
                return json_response(result)
            return result
        except ApiError as exc:
            # A wrong sign-in code must stay counted, or codes could be guessed without limit
            if exc.code != 'bad_code':
                request.env.cr.rollback()
            return json_response({'error': {'code': exc.code, 'message': str(exc)}}, exc.status)
        except PlanLimit as exc:
            request.env.cr.rollback()
            return json_response({'error': {'code': 'plan_limit', 'message': exc.args[0]}}, 402)
        except (UserError, ValidationError) as exc:
            request.env.cr.rollback()
            return json_response({'error': {'code': 'user_error', 'message': exc.args[0]}}, 400)
        except (AccessDenied, AccessError, Forbidden):
            request.env.cr.rollback()
            return json_response({'error': {'code': 'forbidden', 'message': 'Not allowed.'}}, 403)
        except NotFound:
            request.env.cr.rollback()
            return json_response({'error': {'code': 'not_found', 'message': 'Not found.'}}, 404)
        except psycopg2.IntegrityError:
            # Two taps at once, or something that exists already (a label with the same name)
            _logger.info('Refused by a database rule: %s', request.httprequest.path, exc_info=True)
            request.env.cr.rollback()
            return json_response({'error': {'code': 'conflict', 'message': 'This was already saved.'}}, 409)
        except (ValueError, OverflowError, psycopg2.DataError):
            # Text where a number belongs, a number out of range, a date that does not exist...
            _logger.info('Bad value sent to %s', request.httprequest.path, exc_info=True)
            request.env.cr.rollback()
            return json_response(BAD_VALUE, 400)
        except (TypeError, AttributeError, KeyError):
            # Usually a list or object where text belongs, but it can be our own mistake: keep it in
            # the error log (and Sentry). Database conflicts are not caught: Odoo runs those again.
            _logger.exception('Could not handle the request to %s', request.httprequest.path)
            request.env.cr.rollback()
            return json_response(BAD_VALUE, 400)
    return wrapper


# A picture is recognised by its first bytes, not by what the sender calls it: SVG can carry scripts.
IMAGE_STARTS = (b'\xff\xd8\xff', b'\x89PNG\r\n\x1a\n', b'GIF8', b'RIFF')


def image_data(data_url, missing='Send the photo as an image.', max_mb=4):
    """Check a photo sent as a data: URL (JPEG, PNG, WebP or GIF) and return its base64 part."""
    if not isinstance(data_url, str) or not data_url.startswith('data:image/') or ',' not in data_url:
        raise ApiError(missing)
    raw = data_url.split(',', 1)[1]
    if len(raw) > max_mb * 1024 * 1024 * 4 // 3:
        raise ApiError(f'The photo is too large ({max_mb} MB at most).')
    try:
        content = base64.b64decode(raw, validate=True)
    except ValueError as exc:
        raise ApiError('The photo could not be read.') from exc
    if not content.startswith(IMAGE_STARTS):
        raise ApiError('The photo could not be read. Use a JPEG, PNG or WebP picture.')
    return raw


def route(path, methods=('GET',), auth='user', **kw):
    return http.route(PREFIX + path, type='http', auth=auth, methods=list(methods), csrf=False,
                      save_session=True, **kw)


def current_role():
    user = request.env.user
    if user._is_public():
        return None
    if user._is_internal():
        return 'staff'
    # One phone number, one side: an account is a candidate or an employer, never both
    return user.partner_id.jabjob_role


def require_candidate():
    if current_role() != 'candidate':
        raise ApiError('Sign in as a candidate.', 403, 'forbidden')
    cand = request.env['jabjob.candidate'].sudo().search([('user_id', '=', request.env.user.id)], limit=1)
    if not cand:
        raise ApiError('No candidate profile.', 403, 'forbidden')
    return cand


# POST endpoints a team "viewer" may still call: they only read.
VIEWER_POSTS = ('/deck', '/scorecard')


def employer_org(min_role=None):
    """The company of the signed-in employer.

    Team roles: owner > recruiter > viewer. Viewers can look at everything but change
    nothing, so any POST needs at least recruiter unless the caller asks for more.
    """
    if current_role() != 'employer':
        raise ApiError('Sign in as an employer.', 403, 'forbidden')
    partner = request.env.user.partner_id
    if min_role is None and request.httprequest.method != 'GET' and \
            not request.httprequest.path.endswith(VIEWER_POSTS):
        min_role = 'recruiter'
    if min_role:
        rank = {'viewer': 0, 'recruiter': 1, 'owner': 2}
        if rank[partner.jabjob_team_role_of()] < rank[min_role]:
            raise ApiError('Your team role does not allow this. Ask the account owner.', 403, 'team_role')
    return partner.commercial_partner_id


def employer_job(job_id):
    org = employer_org()
    job = request.env['hr.job'].sudo().browse(int(job_id)).exists()
    if not job or job.employer_id != org:
        raise NotFound()
    return job


def employer_applicant(applicant_id):
    org = employer_org()
    app = request.env['hr.applicant'].sudo().with_context(active_test=False).browse(int(applicant_id)).exists()
    if not app or app.job_id.employer_id != org:
        raise NotFound()
    return app


def candidate_applicant(applicant_id):
    cand = require_candidate()
    app = request.env['hr.applicant'].sudo().with_context(active_test=False).browse(int(applicant_id)).exists()
    if not app or app.jabjob_candidate_id != cand:
        raise NotFound()
    return cand, app


def to_ids(values):
    try:
        return [int(v) for v in (values or [])]
    except (TypeError, ValueError) as exc:
        raise ApiError('Expected a list of ids.') from exc
