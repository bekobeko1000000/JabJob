"""Chat between an employer's team and a candidate, one conversation per application.

Opens once the candidate is shortlisted (the employer has shown interest), so candidates
cannot message employers out of the blue. After a "not this time" decision the
conversation stays readable but closed.
"""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..services import texts

MAX_LEN = 2000
WHATSAPP_EVERY = timedelta(hours=2)  # at most one "you have a new message" WhatsApp per chat


class JabjobMessage(models.Model):
    _name = 'jabjob.message'
    _description = 'Chat message between employer and candidate'
    _order = 'id'

    applicant_id = fields.Many2one('hr.applicant', required=True, index=True, ondelete='cascade')
    job_id = fields.Many2one(related='applicant_id.job_id', store=True, index=True)
    side = fields.Selection([('employer', 'Employer'), ('candidate', 'Candidate')], required=True)
    author_id = fields.Many2one('res.users', ondelete='set null')
    body = fields.Text(required=True)
    # not "read": that would replace the ORM's own read() and no back-office list could open
    is_read = fields.Boolean(index=True, help='Read by the other side.')

    @api.model
    def can_chat(self, applicant):
        return (applicant.active and applicant.jabjob_status not in ('sent', 'not_selected')
                and not applicant.jabjob_chat_blocked_by)

    @api.model
    def set_blocked(self, applicant, side, block):
        """One side blocks (or unblocks) the conversation. Only the side that blocked can unblock."""
        current = applicant.jabjob_chat_blocked_by
        if block:
            if not current:
                applicant.sudo().jabjob_chat_blocked_by = side
        elif current == side:
            applicant.sudo().jabjob_chat_blocked_by = False
        elif current:
            raise UserError('Only the person who blocked this conversation can unblock it.')

    @api.model
    def post(self, applicant, side, user, body):
        body = (body or '').strip()
        if not body:
            raise UserError('Write a message first.')
        if len(body) > MAX_LEN:
            raise UserError(f'Messages can be up to {MAX_LEN} characters.')
        if not self.can_chat(applicant):
            raise UserError('This conversation is closed.')
        msg = self.sudo().create({'applicant_id': applicant.id, 'side': side, 'author_id': user.id, 'body': body})
        msg._notify_other_side()
        return msg

    def _notify_other_side(self):
        self.ensure_one()
        app = self.applicant_id
        job = app.job_id
        preview = self.body if len(self.body) <= 120 else self.body[:117] + '…'
        link = f'/messages/{app.id}'
        Push = self.env['jabjob.push.device'].sudo()
        if self.side == 'employer':
            partner = app.partner_id
            name = app.jabjob_employer_name() or self.author_id.name
            lang = texts.lang_of(partner)
            pushed = Push.notify_partner(partner, 'chat', texts.text('chat', lang, name=name, text=preview),
                                         title=texts.text('ttl_chat', lang), path=link)
            if not pushed:
                # No app on the phone: a WhatsApp nudge, not more than once every 2 hours per chat
                recent = self.env['jabjob.notification'].sudo().search_count([
                    ('applicant_id', '=', app.id), ('kind', '=', 'chat'),
                    ('create_date', '>', fields.Datetime.now() - WHATSAPP_EVERY)])
                if not recent:
                    self.env['jabjob.notification'].sudo().create({
                        'partner_id': partner.id, 'phone': partner.phone, 'kind': 'chat', 'applicant_id': app.id,
                        'body': texts.text('chat_whatsapp', lang, name=name, job=job.name),
                    })._deliver()
        elif job.employer_id:
            users = self.env['res.users'].sudo().search([('partner_id', 'child_of', job.employer_id.id)])
            for user in users.filtered(lambda u: u.partner_id.commercial_partner_id == job.employer_id):
                lang = texts.lang_of(user.partner_id)
                Push.notify_partner(user.partner_id, 'chat', texts.text('chat', lang, name=app.partner_name, text=preview),
                                    title=texts.text('ttl_chat', lang), path=link)

    def to_api(self, reader=None):
        """``reader`` is the side that reads: a candidate doesn't see who writes for a confidential job."""
        def author(m):
            if reader == 'candidate' and m.side == 'employer' and m.applicant_id.jabjob_employer_hidden():
                return m.applicant_id.jabjob_employer_name()
            return m.author_id.name or ''
        return [{'id': m.id, 'side': m.side, 'author': author(m), 'body': m.body,
                 'date': fields.Datetime.to_string(m.create_date), 'read': m.is_read} for m in self]

    @api.model
    def unread_for(self, user, role):
        """Unread messages sent to this person (as a candidate, or to their employer team)."""
        if role == 'candidate':
            domain = [('side', '=', 'employer'), ('applicant_id.jabjob_candidate_id.user_id', '=', user.id)]
        elif role == 'employer':
            org = user.partner_id.commercial_partner_id
            domain = [('side', '=', 'candidate'), ('job_id.employer_id', '=', org.id)]
        else:
            return 0
        return self.sudo().search_count(domain + [('is_read', '=', False)])
