from datetime import timedelta

from odoo import fields, models

from ..services import texts


class JabjobSlot(models.Model):
    """A round 2 interview slot the employer offers. When a candidate picks
    it, a calendar event linked to the applicant is created."""
    _name = 'jabjob.slot'
    _description = 'Round 2 interview slot'
    _order = 'start'

    job_id = fields.Many2one('hr.job', required=True, ondelete='cascade', index=True)
    start = fields.Datetime(required=True)
    duration_minutes = fields.Integer(default=30)
    mode = fields.Selection([('in_person', 'In person'), ('video', 'Video call')], default='in_person', required=True)
    location = fields.Char(help='Address or video call link.')
    applicant_id = fields.Many2one('hr.applicant', ondelete='set null', index=True)
    event_id = fields.Many2one('calendar.event', ondelete='set null')

    def to_api(self):
        self.ensure_one()
        return {
            'id': self.id,
            'start': fields.Datetime.to_string(self.start),
            'duration_minutes': self.duration_minutes,
            'mode': self.mode,
            'location': self.location,
            'booked': bool(self.applicant_id),
        }

    def book(self, applicant):
        self.ensure_one()
        job = self.job_id
        partners = applicant.partner_id | (job.employer_user_id.partner_id if job.employer_user_id else self.env['res.partner'])
        event = self.env['calendar.event'].sudo().create({
            'name': f'Round 2: {applicant.partner_name} - {job.name}',
            'start': self.start,
            'stop': self.start + timedelta(minutes=self.duration_minutes or 30),
            'applicant_id': applicant.id,
            'partner_ids': [(6, 0, partners.ids)],
            'location': self.location or '',
            'description': 'Video call' if self.mode == 'video' else 'In person interview',
        })
        self.write({'applicant_id': applicant.id, 'event_id': event.id})
        lang = texts.lang_of(applicant.partner_id)
        self.env['jabjob.notification'].notify(
            applicant.partner_id, 'round2_booked',
            texts.text('round2_booked', lang, job=job.name,
                       when=texts.when(self.start, lang), location=self.location or ''),
            applicant=applicant)
        if job.employer_id:
            self.env['jabjob.inbox'].post_employer(
                job.employer_id, 'slot_booked', link='/employer/calendar', applicant=applicant, push=True,
                values={'name': applicant.partner_name, 'job': job.name,
                        'when': lambda lg: texts.when(self.start, lg)})

    def release(self):
        for slot in self:
            if slot.event_id:
                slot.event_id.sudo().unlink()
        self.write({'applicant_id': False, 'event_id': False})
