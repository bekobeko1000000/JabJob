from datetime import timedelta

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.http import request

from .common import (ApiError, api, body, candidate_applicant, current_role, employer_applicant, employer_org,
                     route)


def _applicant(app_id):
    """The application behind a chat, if the signed-in person may see it, and their side."""
    role = current_role()
    if role == 'candidate':
        return candidate_applicant(app_id)[1], 'candidate'
    if role == 'employer':
        return employer_applicant(app_id), 'employer'
    raise ApiError('Sign in first.', 401, 'auth')


def _photo(partner):
    return f'/api/jabjob/public/photo/{partner.id}' if partner and partner.image_128 else None


def _header(app, side):
    job = app.job_id
    Msg = request.env['jabjob.message'].sudo()
    if side == 'candidate':
        hidden = app.jabjob_employer_hidden()
        other = {'name': app.jabjob_employer_name(), 'photo': None if hidden else _photo(job.employer_id),
                 'verified': bool(job.employer_id.jabjob_verified) and not hidden}
    else:
        other = {'name': app.partner_name, 'photo': _photo(app.partner_id)}
    blocked = app.jabjob_chat_blocked_by
    return {'applicant_id': app.id, 'job': {'id': job.id, 'title': job.name}, 'other': other,
            'status': app.jabjob_status, 'can_send': Msg.can_chat(app),
            'blocked': bool(blocked), 'blocked_by_me': blocked == side}


class JabjobChatApi(http.Controller):

    @route('/chats')
    @api
    def chats(self):
        role = current_role()
        Msg = request.env['jabjob.message'].sudo()
        if role == 'candidate':
            domain = [('applicant_id.jabjob_candidate_id.user_id', '=', request.env.user.id)]
            mine = 'candidate'
        elif role == 'employer':
            domain = [('job_id.employer_id', '=', employer_org().id)]
            mine = 'employer'
        else:
            raise ApiError('Sign in first.', 401, 'auth')
        msgs = Msg.with_context(active_test=False).search(domain, order='id desc', limit=2000)
        threads = {}
        for m in msgs:
            t = threads.get(m.applicant_id.id)
            if not t:
                t = threads[m.applicant_id.id] = dict(_header(m.applicant_id, mine), last={
                    'body': m.body, 'side': m.side, 'date': fields.Datetime.to_string(m.create_date)}, unread=0)
            if m.side != mine and not m.is_read:
                t['unread'] += 1
        return {'threads': list(threads.values()), 'unread': Msg.unread_for(request.env.user, role)}

    @route('/chats/<int:app_id>')
    @api
    def thread(self, app_id, after=None, **_kw):
        app, side = _applicant(app_id)
        Msg = request.env['jabjob.message'].sudo()
        domain = [('applicant_id', '=', app.id)]
        if after:
            domain.append(('id', '>', int(after)))
        msgs = Msg.search(domain)
        msgs.filtered(lambda m: m.side != side and not m.is_read).write({'is_read': True})
        return dict(_header(app, side), messages=msgs.to_api(side), side=side)

    @route('/chats/<int:app_id>', methods=['POST'])
    @api
    def send(self, app_id):
        app, side = _applicant(app_id)
        msg = request.env['jabjob.message'].sudo().post(app, side, request.env.user, body().get('body'))
        return {'message': msg.to_api()[0]}

    @route('/chats/<int:app_id>/block', methods=['POST'])
    @api
    def block(self, app_id):
        """Block or unblock a conversation ({"block": true|false})."""
        app, side = _applicant(app_id)
        request.env['jabjob.message'].sudo().set_blocked(app, side, bool(body().get('block', True)))
        return _header(app, side)

    @route('/chats/<int:app_id>/report', methods=['POST'])
    @api
    def report(self, app_id):
        """Report the other side of a conversation to JabJob's moderators. Also blocks it."""
        app, side = _applicant(app_id)
        data = body()
        accused = app.job_id.employer_user_id if side == 'candidate' else app.jabjob_candidate_id.user_id
        request.env['jabjob.report'].sudo().file(data.get('reason'), user=request.env.user,
                                                 ip=request.httprequest.remote_addr, applicant=app,
                                                 accused=accused, note=data.get('note'))
        request.env['jabjob.message'].sudo().set_blocked(app, side, True)
        return _header(app, side)

    # -- interviews ---------------------------------------------------------
    @route('/employer/calendar')
    @api
    def calendar(self, days=45, **_kw):
        org = employer_org()
        now = fields.Datetime.now()
        slots = request.env['jabjob.slot'].sudo().search([
            ('job_id.employer_id', '=', org.id), ('start', '>=', now - timedelta(days=7)),
            ('start', '<=', now + timedelta(days=min(int(days or 45), 120)))], order='start')
        out = []
        for s in slots:
            item = dict(s.to_api(), job={'id': s.job_id.id, 'title': s.job_id.name})
            if s.applicant_id:
                item['applicant'] = {'id': s.applicant_id.id, 'name': s.applicant_id.partner_name,
                                     'photo': _photo(s.applicant_id.partner_id),
                                     'phone': s.applicant_id.partner_id.phone or ''}
            out.append(item)
        return {'slots': out}

    @route('/slots/<int:slot_id>/ics')
    def ics(self, slot_id):
        slot = request.env['jabjob.slot'].sudo().browse(slot_id).exists()
        role = current_role()
        allowed = slot and (
            (role == 'employer' and slot.job_id.employer_id == request.env.user.partner_id.commercial_partner_id) or
            (role == 'candidate' and slot.applicant_id.jabjob_candidate_id.user_id == request.env.user))
        if not allowed:
            raise NotFound()
        return request.make_response(slot.to_ics(), headers=[
            ('Content-Type', 'text/calendar; charset=utf-8'),
            ('Content-Disposition', f'attachment; filename="jabjob-interview-{slot.id}.ics"')])
