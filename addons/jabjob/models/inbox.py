"""In-app notifications centre (the bell in the app).

Every WhatsApp/SMS message to a person also lands here (see jabjob.notification.notify),
and events that need no message, such as a new applicant for an employer, are posted
directly. Push notifications go out for both when the person has the app installed.
"""
from datetime import timedelta

from odoo import api, fields, models

from ..services import texts

# kind -> (icon name used by the app, title key in services/texts.py)
KINDS = {
    'shortlisted': ('star', 'ttl_shortlisted'),
    'questions': ('video', 'ttl_questions'),
    'round2': ('calendar', 'ttl_round2'),
    'round2_booked': ('calendar', 'ttl_round2_booked'),
    'hired': ('party', 'ttl_hired'),
    'not_selected': ('info', 'ttl_not_selected'),
    'payment': ('card', 'ttl_payment'),
    'video_hidden': ('flag', 'ttl_video_hidden'),
    'new_applicant': ('user', 'ttl_new_applicant'),
    'answers_in': ('video', 'ttl_answers_in'),
    'slot_booked': ('calendar', 'ttl_slot_booked'),
    'chat': ('chat', 'ttl_chat'),
    'interview_reminder': ('clock', 'ttl_interview_reminder'),
    'job_alert': ('bell', 'ttl_job_alert'),
    'invite': ('mail', 'ttl_invite'),
    'team': ('users', 'ttl_team'),
    'broadcast': ('megaphone', 'ttl_broadcast'),
    'verified': ('check', 'ttl_verified'),
    'withdrawn': ('info', 'ttl_withdrawn'),
    'followed_job': ('building', 'ttl_followed_job'),
    'offer': ('party', 'ttl_offer'),
    'offer_accepted': ('party', 'ttl_offer_accepted'),
    'offer_declined': ('info', 'ttl_offer_declined'),
    'reschedule_asked': ('calendar', 'ttl_reschedule_asked'),
    'odoo_pushed': ('check', 'ttl_odoo'),
    'odoo_failed': ('info', 'ttl_odoo'),
    'super_apply': ('star', 'ttl_super_apply'),
    'invite_accepted': ('party', 'ttl_invite_accepted'),
    'referral': ('party', 'ttl_referral'),
    'interview_pack': ('video', 'ttl_interview_pack'),
    'interview_link': ('video', 'ttl_interview_link'),
    'questions_reminder': ('clock', 'ttl_questions_reminder'),
    'no_answers': ('clock', 'ttl_no_answers'),
    'slots_needed': ('calendar', 'ttl_slots_needed'),
    'job_filled': ('party', 'ttl_job_filled'),
    'verify_rejected': ('info', 'ttl_verify_rejected'),
}

KEEP_DAYS = 180


class JabjobInbox(models.Model):
    _name = 'jabjob.inbox'
    _description = 'In-app notification'
    _order = 'id desc'

    user_id = fields.Many2one('res.users', required=True, index=True, ondelete='cascade')
    kind = fields.Char(index=True)
    title = fields.Char()
    body = fields.Text()
    link = fields.Char(help='Path in the app opened when the notification is tapped.')
    # not "read": that would replace the ORM's own read() and no back-office list could open
    is_read = fields.Boolean(index=True)
    applicant_id = fields.Many2one('hr.applicant', ondelete='cascade')
    job_id = fields.Many2one('hr.job', ondelete='cascade')

    @api.model
    def post(self, users, kind, body=None, link=None, title=None, applicant=None, job=None, push=False,
             values=None):
        """Add a notification for each of these users. ``push``: also send a phone push
        (jabjob.notification already pushes the messages it sends). With ``values`` instead of
        ``body``, the text ``kind`` of services/texts.py is written in each person's language."""
        records = self.browse()
        for user in users.filtered('active'):
            lang = texts.lang_of(user.partner_id)
            ttl = title or texts.text(KINDS.get(kind, (None, 'ttl_default'))[1], lang)
            if values is not None:
                body = texts.text(kind, lang, **{k: (v(lang) if callable(v) else v) for k, v in values.items()})
            records |= self.sudo().create({
                'user_id': user.id, 'kind': kind, 'title': ttl, 'body': body, 'link': link or '',
                'applicant_id': applicant.id if applicant else False,
                'job_id': job.id if job else (applicant.job_id.id if applicant else False),
            })
            if push:
                self.env['jabjob.push.device'].sudo().notify_partner(user.partner_id, kind, body, title=ttl,
                                                                     path=link or None)
        return records

    @api.model
    def post_partner(self, partner, kind, body=None, **kw):
        return self.post(partner.user_ids, kind, body, **kw)

    @api.model
    def post_employer(self, org, kind, body=None, **kw):
        """Notify everyone on an employer's team."""
        users = self.env['res.users'].sudo().search(
            [('partner_id', 'child_of', org.id), ('partner_id.jabjob_role', 'in', ('employer', 'candidate'))])
        users = users.filtered(lambda u: u.partner_id.commercial_partner_id == org)
        records = self.post(users, kind, body, **kw)
        self._email_alerts(records)
        return records

    # Hiring events worth an email to HR (the bell and push get everything).
    EMAIL_KINDS = ('answers_in', 'super_apply', 'invite_accepted',
                   'slot_booked', 'withdrawn', 'offer_accepted', 'offer_declined',
                   'reschedule_asked', 'new_applicant', 'odoo_failed', 'verified',
                   'no_answers', 'slots_needed', 'job_filled', 'verify_rejected')

    def _email_alerts(self, records):
        from ..services import email as mailer
        for rec in records.filtered(lambda r: r.kind in self.EMAIL_KINDS):
            partner = rec.user_id.partner_id
            if partner.email and partner.jabjob_email_verified and partner.jabjob_email_alerts:
                mailer.send(self.env, partner.email, rec.title or 'JabJob', rec.body or '', link=rec.link or None,
                            button=texts.text('email_open_app', texts.lang_of(partner)))

    def to_api(self):
        return [{
            'id': n.id, 'kind': n.kind, 'icon': KINDS.get(n.kind, ('bell',))[0], 'title': n.title or '',
            'body': n.body or '', 'link': n.link or '', 'read': n.is_read,
            'date': fields.Datetime.to_string(n.create_date),
        } for n in self]

    @api.model
    def unread_count(self, user):
        return self.sudo().search_count([('user_id', '=', user.id), ('is_read', '=', False)])

    @api.model
    def _cron_clean(self):
        self.sudo().search([('create_date', '<', fields.Datetime.now() - timedelta(days=KEEP_DAYS))]).unlink()
