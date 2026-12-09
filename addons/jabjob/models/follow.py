"""Candidates follow companies and hear about their new jobs."""
from odoo import api, fields, models


class JabjobFollow(models.Model):
    _name = 'jabjob.follow'
    _description = 'Candidate follows a company'

    candidate_id = fields.Many2one('jabjob.candidate', required=True, ondelete='cascade', index=True)
    org_id = fields.Many2one('res.partner', required=True, ondelete='cascade', index=True)

    _uniq = models.Constraint('unique(candidate_id, org_id)', 'Already following.')

    @api.model
    def notify_new_job(self, job):
        """Tell the company's followers about a newly published job (not for confidential jobs)."""
        if job.confidential or not job.employer_id:
            return
        follows = self.sudo().search([('org_id', '=', job.employer_id.id)])
        users = follows.candidate_id.user_id.filtered('active')
        if users:
            self.env['jabjob.inbox'].post(users, 'followed_job', link=f'/j/{job.share_token}', job=job, push=True,
                                          values={'company': job.employer_id.name, 'job': job.name})
