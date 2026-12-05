from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    jabjob_role = fields.Selection([('candidate', 'Candidate'), ('employer', 'Employer')],
                                   string='JabJob account', index=True)
    jabjob_candidate_ids = fields.One2many('jabjob.candidate', 'partner_id')
