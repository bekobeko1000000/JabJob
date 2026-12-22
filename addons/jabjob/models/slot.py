import re
import secrets
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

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
    location = fields.Char(help='Address, or for a video call the employer\'s own meeting link (optional).')
    meeting_url = fields.Char('Video call link', help='Made automatically for video calls when the employer '
                                                      'gives no link of their own (a free Jitsi Meet room).')
    applicant_id = fields.Many2one('hr.applicant', ondelete='set null', index=True)
    event_id = fields.Many2one('calendar.event', ondelete='set null')
    reminded_day = fields.Boolean(help='Reminder sent the day before.')
    reminded_soon = fields.Boolean(help='Reminder sent two hours before.')

    def to_api(self):
        self.ensure_one()
        return {
            'id': self.id,
            'start': fields.Datetime.to_string(self.start),
            'duration_minutes': self.duration_minutes,
            'mode': self.mode,
            'location': self.location,
            'meeting_url': self.meeting_url or None,
            'booked': bool(self.applicant_id),
            'interview_id': self.env['jabjob.interview'].sudo().search(
                [('slot_id', '=', self.id), ('state', '!=', 'cancelled')], limit=1).id or None,
        }

    def _jj_meeting_url(self, applicant=None):
        """The link both sides open for a video interview: the employer's own (Zoom, Meet, Teams) when the
        location is a link, otherwise a private Jitsi Meet room that needs no account or app."""
        self.ensure_one()
        if self.mode != 'video':
            return False
        found = re.search(r'https?://\S+', self.location or '')
        if found:
            return found.group(0)
        from .interview import rooms_enabled
        if applicant and rooms_enabled():
            # JabJob's own interview room: no account or app for the candidate, AI help for the interviewer
            return self.env['jabjob.interview'].for_applicant(applicant, slot=self).join_url()
        base = (__import__('os').environ.get('JABJOB_MEET_BASE') or 'https://meet.jit.si').rstrip('/')
        return f'{base}/JabJob-{self.job_id.id}-{secrets.token_urlsafe(10).replace("_", "").replace("-", "")}'

    def book(self, applicant):
        self.ensure_one()
        job = self.job_id
        if self.mode == 'video' and not self.meeting_url:
            self.meeting_url = self._jj_meeting_url(applicant)
        partners = applicant.partner_id | (job.employer_user_id.partner_id if job.employer_user_id else self.env['res.partner'])
        event = self.env['calendar.event'].sudo().create({
            'name': f'Round 2: {applicant.partner_name} - {job.name}',
            'start': self.start,
            'stop': self.start + timedelta(minutes=self.duration_minutes or 30),
            'applicant_id': applicant.id,
            'partner_ids': [(6, 0, partners.ids)],
            'location': self.meeting_url or self.location or '',
            'videocall_location': self.meeting_url or False,
            'description': 'Video call' if self.mode == 'video' else 'In person interview',
        })
        self.write({'applicant_id': applicant.id, 'event_id': event.id})
        lang = texts.lang_of(applicant.partner_id)
        self.env['jabjob.notification'].notify(
            applicant.partner_id, 'round2_booked',
            texts.text('round2_booked', lang, job=job.name,
                       when=texts.when(self.start, lang), location=self.meeting_url or self.location or ''),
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
            rooms = self.env['jabjob.interview'].sudo().search([('slot_id', '=', slot.id)])
            rooms.filtered(lambda r: r.state == 'scheduled').write({'state': 'cancelled'})
            rooms.write({'slot_id': False})
        self.write({'applicant_id': False, 'event_id': False, 'meeting_url': False,
                    'reminded_day': False, 'reminded_soon': False})

    def jabjob_ask_another_time(self, applicant, note=None):
        """The candidate cannot make it: free the slot (they can pick another one or wait for new times)
        and tell the employer team."""
        self.ensure_one()
        if self.applicant_id != applicant:
            raise UserError('This interview is not booked by you.')
        when = self.start
        self.release()
        org = self.job_id.employer_id
        if org:
            self.env['jabjob.inbox'].post_employer(
                org, 'reschedule_asked', link='/employer/calendar', applicant=applicant, push=True,
                values={'name': applicant.partner_name or '', 'job': self.job_id.name,
                        'when': lambda lg: texts.when(when, lg), 'note': (note or '')[:300]})

    @api.model
    def _cron_reminders(self):
        """WhatsApp/push reminders to the candidate (and the bell for the employer team):
        the day before and two hours before a booked interview."""
        now = fields.Datetime.now()
        for flag, window in (('reminded_soon', timedelta(hours=2)), ('reminded_day', timedelta(hours=24))):
            slots = self.sudo().search([('applicant_id', '!=', False), (flag, '=', False),
                                        ('start', '>', now), ('start', '<=', now + window)])
            for slot in slots:
                app = slot.applicant_id
                if app.jabjob_status not in ('shortlisted', 'answers_sent', 'round2', 'offer'):
                    slot.write({'reminded_soon': True, 'reminded_day': True})
                    continue
                lang = texts.lang_of(app.partner_id)
                self.env['jabjob.notification'].notify(
                    app.partner_id, 'interview_reminder',
                    texts.text('interview_reminder', lang, job=slot.job_id.name, when=texts.when(slot.start, lang),
                               location=slot.meeting_url or slot.location or ''), applicant=app)
                if slot.job_id.employer_id and flag == 'reminded_soon':
                    self.env['jabjob.inbox'].post_employer(
                        slot.job_id.employer_id, 'interview_reminder', link='/employer/calendar', applicant=app,
                        values={'job': f'{slot.job_id.name} ({app.partner_name})',
                                'when': lambda lg, s=slot: texts.when(s.start, lg),
                                'location': slot.meeting_url or slot.location or ''})
                # the 2-hour reminder makes the day-before one pointless
                slot.write({flag: True, 'reminded_day': True})

    def to_ics(self):
        """The interview as an .ics file for the phone's calendar."""
        self.ensure_one()
        def stamp(dt):
            return dt.strftime('%Y%m%dT%H%M%SZ')
        end = self.start + timedelta(minutes=self.duration_minutes or 30)
        title = f'Interview: {self.job_id.name}'
        if self.applicant_id:
            title += f' - {self.applicant_id.partner_name}'
        esc = lambda v: (v or '').replace('\\', '\\\\').replace(',', '\\,').replace(';', '\\;').replace('\n', '\\n')
        lines = [
            'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//JabJob//Interviews//EN', 'METHOD:PUBLISH',
            'BEGIN:VEVENT', f'UID:jabjob-slot-{self.id}@jabjobs.com', f'DTSTAMP:{stamp(fields.Datetime.now())}',
            f'DTSTART:{stamp(self.start)}', f'DTEND:{stamp(end)}', f'SUMMARY:{esc(title)}',
            f'LOCATION:{esc(self.meeting_url or self.location)}',
            f'DESCRIPTION:{esc("Video call" if self.mode == "video" else "In person interview")} - JabJob',
            'BEGIN:VALARM', 'TRIGGER:-PT1H', 'ACTION:DISPLAY', 'DESCRIPTION:Interview in 1 hour', 'END:VALARM',
            'END:VEVENT', 'END:VCALENDAR',
        ]
        return '\r\n'.join(lines) + '\r\n'
