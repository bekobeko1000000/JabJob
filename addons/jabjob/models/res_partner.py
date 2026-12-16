from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    jabjob_role = fields.Selection([('candidate', 'Candidate'), ('employer', 'Employer')],
                                   string='JabJob account', index=True)
    jabjob_lang = fields.Selection([('en', 'English'), ('ar', 'Arabic')], string='JabJob language',
                                   default='en', help='Language of WhatsApp/SMS messages, set from the app.')
    jabjob_candidate_ids = fields.One2many('jabjob.candidate', 'partner_id')
    # PDPL retention: accounts unused for jabjob.retention.inactive_account_days are deleted.
    jabjob_last_active = fields.Datetime('Last used JabJob', default=fields.Datetime.now, index=True)
    jabjob_marketing_ok = fields.Boolean('Agreed to marketing', readonly=True,
                                         help='Latest marketing consent (PDPL). Set from consent records only.')
    jabjob_retention_warned = fields.Datetime('Warned before deletion',
                                              help='When we told this person their unused account will be deleted.')
    jabjob_verified = fields.Boolean('Verified employer', tracking=False,
                                     help='Checked by JabJob staff: jobs and the company page show a Verified badge.')

    # -- email for employers (sign-in, alerts, receipts) -------------------
    jabjob_email_verified = fields.Boolean(
        'Email confirmed', help='The person confirmed this email with a code: they can sign in with it and get '
                                'alerts and receipts there.')
    jabjob_email_alerts = fields.Boolean('Email alerts', default=True,
                                         help='Send hiring alerts (new answers, bookings, offers) by email too.')

    # -- connector to the employer's own Odoo (company partner) ------------
    jabjob_odoo_url = fields.Char('Odoo address', help='e.g. https://mycompany.odoo.com')
    jabjob_odoo_db = fields.Char('Odoo database')
    jabjob_odoo_login = fields.Char('Odoo user (email)')
    jabjob_odoo_key = fields.Char('Odoo API key', groups='base.group_system',
                                  help='An API key made in Odoo: Preferences > Account Security > New API Key.')
    jabjob_odoo_auto = fields.Boolean('Add hires to Odoo automatically', default=True)
    jabjob_odoo_status = fields.Char('Odoo connection status', readonly=True)
