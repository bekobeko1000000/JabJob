"""Endpoints that close the Wuzzuf gaps: offers, interview time changes, saved question sets,
shortlist export, the employer's Odoo connector, "who viewed my Vesume", email sign-in and alerts,
and the free candidate boost."""
import io
import re

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.exceptions import AccessDenied, UserError
from odoo.http import request

from .auth import _lang, _me
from .common import (ApiError, api, body, candidate_applicant, current_role, employer_applicant, employer_job,
                     employer_org, require_candidate, route)

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def _email(value):
    value = (value or '').strip().lower()
    if not EMAIL_RE.match(value) or len(value) > 120:
        raise ApiError('Enter a valid email address.')
    return value


def _app_employer(app):
    from .employer import _with_contact
    return _with_contact(app, app.to_api_employer())


class JabjobClosingApi(http.Controller):

    # -- offer step ------------------------------------------------------------------
    @route('/employer/applicants/<int:app_id>/offer', methods=['POST'])
    @api
    def make_offer(self, app_id):
        app = employer_applicant(app_id)
        data = body()
        try:
            app.jabjob_make_offer(pay=data.get('pay'), pay_period=data.get('pay_period'),
                                  start_date=data.get('start_date') or None, place=data.get('place'),
                                  note=data.get('note'))
        except ValueError as exc:
            raise ApiError('Use a date like 2027-01-31.') from exc
        return {'applicant': _app_employer(app)}

    @route('/candidate/applications/<int:app_id>/offer', methods=['POST'])
    @api
    def answer_offer(self, app_id):
        _cand, app = candidate_applicant(app_id)
        data = body()
        app.jabjob_answer_offer(bool(data.get('accept')), note=data.get('note'))
        return {'application': app.to_api_candidate()}

    # -- interview: ask for another time ------------------------------------------
    @route('/candidate/applications/<int:app_id>/reschedule', methods=['POST'])
    @api
    def reschedule(self, app_id):
        _cand, app = candidate_applicant(app_id)
        slot = request.env['jabjob.slot'].sudo().search([('applicant_id', '=', app.id)], limit=1)
        if not slot:
            raise ApiError('You have no interview booked.')
        if slot.start <= fields.Datetime.now():
            raise ApiError('This interview time has passed.')
        slot.jabjob_ask_another_time(app, note=body().get('note'))
        return {'application': app.to_api_candidate()}

    # -- saved video-question sets -----------------------------------------------------
    @route('/employer/question-sets')
    @api
    def question_sets(self):
        org = employer_org()
        sets = request.env['jabjob.question.set'].sudo().search([('employer_id', '=', org.id)])
        return {'sets': sets.to_api()}

    @route('/employer/question-sets', methods=['POST'])
    @api
    def save_question_set(self):
        org = employer_org()
        data = body()
        role = None
        questions = data.get('questions')
        if data.get('job_id'):
            job = employer_job(data['job_id'])
            questions = [{'text': q.text, 'max_seconds': q.max_seconds} for q in job.question_ids]
            role = job.jabjob_role_id or None
        if data.get('role_id'):
            role = request.env['jabjob.role'].sudo().browse(int(data['role_id'])).exists() or None
        if isinstance(questions, list):
            questions = [q if isinstance(q, dict) else {'text': str(q)} for q in questions]
        qset = request.env['jabjob.question.set'].save_for(org, data.get('name'), questions, role=role)
        return {'set': qset.to_api()[0]}

    @route('/employer/question-sets/<int:set_id>/delete', methods=['POST'])
    @api
    def delete_question_set(self, set_id):
        org = employer_org()
        qset = request.env['jabjob.question.set'].sudo().browse(set_id).exists()
        if not qset or qset.employer_id != org:
            raise NotFound()
        qset.unlink()
        return {'ok': True}

    @route('/employer/jobs/<int:job_id>/question-sets/<int:set_id>/apply', methods=['POST'])
    @api
    def apply_question_set(self, job_id, set_id):
        job = employer_job(job_id)
        qset = request.env['jabjob.question.set'].sudo().browse(set_id).exists()
        if not qset or qset.employer_id != job.employer_id:
            raise NotFound()
        qset.apply_to(job)
        from .employer import _job_detail
        return {'job': _job_detail(job)}

    # -- export to Excel -------------------------------------------------------------------
    @route('/employer/jobs/<int:job_id>/export')
    def export(self, job_id, scope='all', **kw):
        """The job's applicants as an .xlsx file (opened in a new tab, so plain HTTP, not JSON)."""
        try:
            job = employer_job(job_id)
        except (ApiError, NotFound):
            return request.not_found()
        import xlsxwriter
        Apps = request.env['hr.applicant'].sudo().with_context(active_test=False)
        apps = Apps.search([('job_id', '=', job.id)], order='employer_rating desc, match_score desc, id')
        if scope == 'shortlist':
            apps = apps.filtered(lambda a: a.jabjob_status in (
                'shortlisted', 'answer_questions', 'answers_sent', 'round2', 'offer', 'hired'))
        Card = request.env['jabjob.scorecard'].sudo()
        status_names = dict(request.env['hr.applicant']._fields['jabjob_status'].selection)
        buf = io.BytesIO()
        book = xlsxwriter.Workbook(buf, {'in_memory': True})
        # Excel refuses some characters in a sheet name, and the name "History"
        title = re.sub(r"[\[\]:*?/\\]", '-', job.name or '').strip("' ")[:31].strip("' ")
        sheet = book.add_worksheet(title if title and title.lower() != 'history' else 'Applicants')
        head = book.add_format({'bold': True, 'bg_color': '#C6F432', 'border': 1})
        date_fmt = book.add_format({'num_format': 'yyyy-mm-dd'})
        cols = ['Name', 'Phone', 'Status', 'Applied', 'Area', 'Languages', 'Experience', 'Expected pay',
                'Match %', 'Rating', 'Team score', 'Labels', 'Interview', 'Offer', 'Notes', 'Vesume link']
        widths = [22, 16, 16, 12, 18, 26, 14, 16, 8, 8, 10, 18, 18, 24, 30, 40]
        for i, (c, w) in enumerate(zip(cols, widths)):
            sheet.write(0, i, c, head)
            sheet.set_column(i, i, w)
        from ..services.links import share_base
        base = share_base(request.env)
        for r, app in enumerate(apps, start=1):
            cand = app.jabjob_candidate_id
            # Contact details only from round 2 on, as on screen.
            phone = app.partner_id.phone if app.jabjob_status in ('round2', 'offer', 'hired') else ''
            langs = ', '.join(f'{l.language_id.name} {l.level}' for l in cand.language_line_ids) if cand else ''
            pay = f'{cand.pay_min:,.0f}-{cand.pay_max:,.0f}' if cand and (cand.pay_min or cand.pay_max) and \
                not cand.hide_pay else ''
            slot = request.env['jabjob.slot'].sudo().search([('applicant_id', '=', app.id)], limit=1)
            offer = app._jj_offer_api()
            offer_txt = ''
            if offer:
                offer_txt = f"{offer['pay'] or ''} {offer['currency'] or ''} from {offer['start_date'] or '-'}" \
                            f"{' (' + offer['answer'] + ')' if offer['answer'] else ''}"
            score = Card.summary(app.scorecard_ids).get('average')
            row = [app.partner_name or '', phone or '', status_names.get(app.jabjob_status, ''), None,
                   cand.area_id.display_name if cand and cand.area_id else '', langs,
                   dict(cand._fields['experience'].selection).get(cand.experience, '') if cand else '', pay,
                   app.match_score or '', app.employer_rating or '', score or '',
                   ', '.join(app.jabjob_label_ids.mapped('name')),
                   fields.Datetime.to_string(slot.start)[:16] if slot else '', offer_txt.strip(),
                   app.employer_notes or '',
                   f'{base}/card/{cand.public_slug}' if cand and cand.public_slug and cand.skill_card_public else '']
            for c, val in enumerate(row):
                if c == 3:
                    sheet.write_datetime(r, c, app.create_date, date_fmt)
                elif isinstance(val, str):
                    sheet.write_string(r, c, val[:32000])  # text stays text: "=1+1" in a name is not a formula
                else:
                    sheet.write(r, c, val)
        sheet.freeze_panes(1, 1)
        sheet.autofilter(0, 0, max(len(apps), 1), len(cols) - 1)
        book.close()
        name = re.sub(r'[^A-Za-z0-9]+', '-', job.name or 'job').strip('-') or 'job'
        return request.make_response(buf.getvalue(), headers=[
            ('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
            ('Content-Disposition', f'attachment; filename="JabJob-{name}-{scope}.xlsx"'),
            ('Cache-Control', 'no-store')])

    # -- the employer's own Odoo ----------------------------------------------------------
    def _odoo_api(self, org):
        org = org.sudo()
        return {'url': org.jabjob_odoo_url or '', 'db': org.jabjob_odoo_db or '',
                'login': org.jabjob_odoo_login or '', 'has_key': bool(org.jabjob_odoo_key),
                'auto': bool(org.jabjob_odoo_auto), 'status': org.jabjob_odoo_status or '',
                'connected': bool(org.jabjob_odoo_url and org.jabjob_odoo_key
                                  and (org.jabjob_odoo_status or '').startswith('Connected'))}

    @route('/employer/odoo')
    @api
    def odoo_get(self):
        return {'odoo': self._odoo_api(employer_org())}

    @route('/employer/odoo', methods=['POST'])
    @api
    def odoo_save(self):
        org = employer_org('owner').sudo()
        data = body()
        vals = {}
        for key, field in (('url', 'jabjob_odoo_url'), ('db', 'jabjob_odoo_db'), ('login', 'jabjob_odoo_login')):
            if key in data:
                vals[field] = (data[key] or '').strip()[:200] or False
        if vals.get('jabjob_odoo_url'):
            vals['jabjob_odoo_url'] = vals['jabjob_odoo_url'].rstrip('/')
            if not vals['jabjob_odoo_url'].startswith('https://'):
                raise ApiError('The Odoo address must start with https://')
        if data.get('key'):
            vals['jabjob_odoo_key'] = str(data['key']).strip()[:200]
        if 'auto' in data:
            vals['jabjob_odoo_auto'] = bool(data['auto'])
        if data.get('disconnect'):
            vals = {'jabjob_odoo_url': False, 'jabjob_odoo_db': False, 'jabjob_odoo_login': False,
                    'jabjob_odoo_key': False, 'jabjob_odoo_status': False}
        org.write(vals)
        out = {'odoo': self._odoo_api(org)}
        if not data.get('disconnect') and org.jabjob_odoo_url and org.jabjob_odoo_key:
            ok, status = request.env['jabjob.odoo.connector'].sudo().test(org)
            out.update(ok=ok, odoo=self._odoo_api(org))
        return out

    @route('/employer/odoo/test', methods=['POST'])
    @api
    def odoo_test(self):
        org = employer_org('owner')
        ok, status = request.env['jabjob.odoo.connector'].sudo().test(org)
        return {'ok': ok, 'odoo': self._odoo_api(org)}

    @route('/employer/applicants/<int:app_id>/odoo-push', methods=['POST'])
    @api
    def odoo_push(self, app_id):
        app = employer_applicant(app_id)
        if app.jabjob_status != 'hired':
            raise ApiError('Only hired candidates are added to Odoo.')
        ok = request.env['jabjob.odoo.connector'].sudo().push_hire(app)
        return {'ok': ok, 'applicant': _app_employer(app)}

    # -- who viewed my Vesume ---------------------------------------------------------------
    @route('/candidate/viewers')
    @api
    def viewers(self):
        cand = require_candidate()
        rows = request.env['jabjob.vesume.view'].for_candidate(cand)
        return {'viewers': rows, 'total': len(rows)}

    # -- free candidate boost ------------------------------------------------------------------
    @route('/candidate/boost/free', methods=['POST'])
    @api
    def boost_free(self):
        cand = require_candidate()
        until = request.env['jabjob.payment'].sudo().activate_free_boost(cand, request.env.user)
        return {'featured_until': until.isoformat() + 'Z'}

    # -- email: confirm, alerts, sign-in -------------------------------------------------------
    @staticmethod
    def _email_state():
        p = request.env.user.partner_id.sudo()
        return {'email': p.email or '', 'verified': bool(p.jabjob_email_verified),
                'alerts': bool(p.jabjob_email_alerts)}

    @route('/account/email')
    @api
    def email_get(self):
        if not current_role():
            raise ApiError('Sign in first.', 401, 'auth')
        return self._email_state()

    @route('/account/email', methods=['POST'])
    @api
    def email_start(self):
        """Save an email and send a code to confirm it."""
        if not current_role():
            raise ApiError('Sign in first.', 401, 'auth')
        email = _email(body().get('email'))
        user = request.env.user
        clash = request.env['res.partner'].sudo().search(
            [('email', '=ilike', email), ('jabjob_email_verified', '=', True), ('id', '!=', user.partner_id.id)],
            limit=1)
        if clash:
            raise ApiError('This email is already used by another JabJob account.')
        user.partner_id.sudo().write({'email': email, 'jabjob_email_verified': False})
        _phone, code = request.env['jabjob.otp'].sudo().issue(
            user.login, ip=request.httprequest.remote_addr, send=True, email=email, purpose=f'email:{email}',
            lang=_lang(user.partner_id.jabjob_lang))
        out = {'sent': True}
        from .auth import _show_code
        if _show_code(request.env, user.login):
            out['debug_code'] = code
        return out

    @route('/account/email/confirm', methods=['POST'])
    @api
    def email_confirm(self):
        if not current_role():
            raise ApiError('Sign in first.', 401, 'auth')
        user = request.env.user
        # Only the code that went to this address proves it is theirs
        email = (user.partner_id.sudo().email or '').strip().lower()
        if not email or not request.env['jabjob.otp'].sudo().verify(
                user.login, body().get('code'), purpose=f'email:{email}'):
            raise ApiError('Wrong or expired code.', 401, 'bad_code')
        user.partner_id.sudo().jabjob_email_verified = True
        return self._email_state()

    @route('/account/email/alerts', methods=['POST'])
    @api
    def email_alerts(self):
        if not current_role():
            raise ApiError('Sign in first.', 401, 'auth')
        request.env.user.partner_id.sudo().jabjob_email_alerts = bool(body().get('on'))
        return self._email_state()

    def _user_by_email(self, email):
        partners = request.env['res.partner'].sudo().search(
            [('email', '=ilike', email), ('jabjob_email_verified', '=', True)], limit=1)
        user = partners.user_ids[:1]
        return user if user and user.active else None

    @route('/auth/email/request', methods=['POST'], auth='public')
    @api
    def email_request(self):
        """Send a sign-in code to a confirmed email. Answers the same whether or not the email is known."""
        data = body()
        email = _email(data.get('email'))
        user = self._user_by_email(email)
        out = {'sent': True}
        if user:
            try:
                _phone, code = request.env['jabjob.otp'].sudo().issue(
                    user.login, ip=request.httprequest.remote_addr, send=True, email=email,
                    lang=_lang(data.get('lang')))
            except UserError as exc:
                raise ApiError(str(exc)) from exc
            from .auth import _show_code
            if _show_code(request.env, user.login):
                out['debug_code'] = code
        return out

    @route('/auth/email/verify', methods=['POST'], auth='public')
    @api
    def email_verify(self):
        data = body()
        email = _email(data.get('email'))
        user = self._user_by_email(email)
        if not user:
            raise ApiError('Wrong or expired code.', 401, 'bad_code')
        try:
            request.session.authenticate(request.env, {'login': user.login, 'type': 'jabjob_otp',
                                                       'code': (data.get('code') or '').strip()})
        except AccessDenied as exc:
            raise ApiError('Wrong or expired code.', 401, 'bad_code') from exc
        return _me()

    # -- receipts by email -----------------------------------------------------------------------
    @route('/employer/payments/<string:ref>/email', methods=['POST'])
    @api
    def email_payment(self, ref):
        org = employer_org()
        pay = request.env['jabjob.payment'].sudo().search(
            [('reference', '=', ref), ('employer_id', '=', org.id), ('state', '=', 'paid')], limit=1)
        if not pay:
            raise NotFound()
        partner = request.env.user.partner_id
        if not (partner.email and partner.jabjob_email_verified):
            raise ApiError('Add and confirm your email in Account first.', 400, 'no_email')
        return {'sent': pay.email_receipt(to=partner.email)}
