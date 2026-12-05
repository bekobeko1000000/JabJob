from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    jabjob_role = fields.Selection([('candidate', 'Candidate'), ('employer', 'Employer')],
                                   string='JabJob account', index=True)
    jabjob_lang = fields.Selection([('en', 'English'), ('ar', 'Arabic')], string='JabJob language',
                                   default='en', help='Language of WhatsApp/SMS messages, set from the app.')
    jabjob_candidate_ids = fields.One2many('jabjob.candidate', 'partner_id')
    jabjob_verified = fields.Boolean('Verified employer', tracking=False,
                                     help='Checked by JabJob staff: jobs and the company page show a Verified badge.')
