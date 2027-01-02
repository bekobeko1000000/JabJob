from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..services import texts

AUTO_HIDE_REPORTS = 3      # distinct people reporting the same video or job hide it until reviewed
DAILY_REPORTS_PER_IP = 20

REASONS = [
    ('inappropriate', 'Nudity or sexual content'),
    ('offensive', 'Hate, violence or harassment'),
    ('fake', 'Fake person or scam'),
    ('spam', 'Spam or advertising'),
    ('personal_data', 'Shares private information'),
    ('other', 'Something else'),
]


class JabjobReport(models.Model):
    _name = 'jabjob.report'
    _description = 'Reported video or job'
    _order = 'state, create_date desc'

    video_id = fields.Many2one('jabjob.video', ondelete='cascade', index=True)
    job_id = fields.Many2one('hr.job', ondelete='cascade', index=True)
    candidate_id = fields.Many2one(related='video_id.candidate_id', store=True, string='Candidate')
    employer_id = fields.Many2one(related='job_id.employer_id', store=True, string='Employer')
    applicant_id = fields.Many2one('hr.applicant', string='Chat', ondelete='cascade', index=True,
                                   help='A conversation reported by one of its two sides.')
    accused_user_id = fields.Many2one('res.users', string='Reported person', ondelete='set null',
                                      help='For chat reports: the other side of the conversation.')
    reason = fields.Selection(REASONS, required=True)
    note = fields.Text()
    reporter_id = fields.Many2one('res.users', string='Reported by', help='Empty when reported without signing in.')
    reporter_ip = fields.Char()
    state = fields.Selection([('open', 'To review'), ('hidden', 'Content hidden'), ('dismissed', 'Dismissed')],
                             default='open', required=True, index=True)
    auto_hidden = fields.Boolean(help='Hidden automatically after several reports; waiting for review.')
    reviewed_by = fields.Many2one('res.users')
    reviewed_date = fields.Datetime()
    target_state = fields.Char(compute='_compute_target_state', string='Now')

    @api.depends('video_id.state', 'job_id.jabjob_state', 'applicant_id.jabjob_chat_blocked_by')
    def _compute_target_state(self):
        for r in self:
            if r.applicant_id:
                r.target_state = 'blocked' if r.applicant_id.jabjob_chat_blocked_by else 'open'
            else:
                r.target_state = r.video_id.state if r.video_id else r.job_id.jabjob_state

    # -- reporting -------------------------------------------------------
    @api.model
    def file(self, reason, user=None, ip=None, video=None, job=None, note=None, applicant=None, accused=None):
        """Someone reports a video, a job or a chat. One report per person per item."""
        if [bool(video), bool(job), bool(applicant)].count(True) != 1:
            raise UserError('Report one video, job or chat.')
        if reason not in dict(REASONS):
            raise UserError('Pick a reason.')
        target = ([('video_id', '=', video.id)] if video else [('job_id', '=', job.id)] if job
                  else [('applicant_id', '=', applicant.id)])
        who = [('reporter_id', '=', user.id)] if user else [('reporter_ip', '=', ip), ('reporter_id', '=', False)]
        if self.search_count(target + who):
            return self.search(target + who, limit=1)
        if ip and self.search_count([('reporter_ip', '=', ip),
                                     ('create_date', '>', fields.Datetime.now() - timedelta(days=1))]) \
                >= DAILY_REPORTS_PER_IP:
            raise UserError('Too many reports today. Please try again tomorrow.')
        rep = self.create({'video_id': video.id if video else False, 'job_id': job.id if job else False,
                           'applicant_id': applicant.id if applicant else False,
                           'accused_user_id': accused.id if accused else False,
                           'reason': reason, 'note': (note or '')[:1000] or False,
                           'reporter_id': user.id if user else False, 'reporter_ip': ip})
        rep._auto_hide()
        return rep

    def _auto_hide(self):
        for r in self.filtered(lambda x: not x.applicant_id):  # a reported chat is blocked at once instead
            open_reports = self.search([('state', '=', 'open')] + (
                [('video_id', '=', r.video_id.id)] if r.video_id else [('job_id', '=', r.job_id.id)]))
            people = {x.reporter_id.id or x.reporter_ip for x in open_reports}
            if len(people) < AUTO_HIDE_REPORTS:
                continue
            if r.video_id and r.video_id.state == 'published':
                r.video_id.state = 'hidden'
                open_reports.auto_hidden = True
            elif r.job_id and r.job_id.jabjob_state == 'published':
                r.job_id.write({'jabjob_state': 'closed', 'jabjob_moderated': True})
                open_reports.auto_hidden = True

    def _siblings(self):
        """All open reports on the same items."""
        return self.search([('state', '=', 'open'), '|', '|',
                            ('video_id', 'in', self.video_id.ids), ('job_id', 'in', self.job_id.ids),
                            ('applicant_id', 'in', self.applicant_id.ids)])

    # -- review (JabJob staff) --------------------------------------------
    def action_hide(self):
        for r in self:
            if r.video_id and r.video_id.state != 'hidden':
                r.video_id.state = 'hidden'
                self.env['jabjob.notification'].notify(
                    r.video_id.candidate_id.partner_id, 'video_hidden',
                    texts.text('video_hidden', texts.lang_of(r.video_id.candidate_id.partner_id)))
            if r.job_id:
                r.job_id.write({'jabjob_state': 'closed', 'jabjob_moderated': True})
        self._siblings().write({'state': 'hidden', 'reviewed_by': self.env.uid,
                                'reviewed_date': fields.Datetime.now()})

    def action_dismiss(self):
        """Nothing wrong: dismiss the reports and bring back anything hidden automatically."""
        # Any report on the item will do: one that came in after the hiding is not marked itself
        for r in self._siblings().filtered('auto_hidden'):
            if r.video_id.state == 'hidden':
                r.video_id.state = 'published'
            if r.job_id.jabjob_state == 'closed':
                r.job_id.write({'jabjob_state': 'published', 'jabjob_moderated': False})
        self._siblings().write({'state': 'dismissed', 'reviewed_by': self.env.uid,
                                'reviewed_date': fields.Datetime.now()})

    def action_block_account(self):
        """Hide the content and switch off the account that posted it."""
        self.action_hide()
        users = (self.video_id.candidate_id.user_id | self.job_id.employer_user_id
                 | self.accused_user_id).filtered(lambda u: u.share)
        # Everything else they have online goes too, not only what was reported
        self.env['jabjob.video'].sudo().search([
            ('candidate_id.user_id', 'in', users.ids), ('state', '=', 'published')]).write({'state': 'hidden'})
        self.env['hr.job'].sudo().search([
            ('employer_user_id', 'in', users.ids), ('jabjob_state', 'in', ('published', 'pending'))]).write(
                {'jabjob_state': 'closed', 'jabjob_moderated': True})
        users.sudo().write({'active': False})
