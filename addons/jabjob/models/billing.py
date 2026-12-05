"""Employer plans, subscriptions and Paymob payments.

Plans mirror the pricing sheet (40% below Wuzzuf): each has a number of jobs that can be
opened and candidates that can be shortlisted ("unlocks") per 30 days. Employers without a
paid plan are on Free. Limits are enforced only when JABJOB_BILLING=1, so testers are not
blocked before launch.
"""
import logging
import os
import uuid
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..services import paymob, texts

_logger = logging.getLogger(__name__)

PERIODS = {1: 'price_month', 3: 'price_quarter', 12: 'price_year'}


def billing_enforced():
    return os.environ.get('JABJOB_BILLING', '').strip() in ('1', 'true', 'True')


class PlanLimit(UserError):
    """Raised when an employer reaches the limit of their plan (the API turns it into code plan_limit)."""


class JabjobPlan(models.Model):
    _name = 'jabjob.plan'
    _description = 'Employer plan'
    _order = 'sequence, id'

    code = fields.Char(required=True, index=True)
    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    currency = fields.Char(default='EGP', required=True)
    price_month = fields.Float('Price, 1 month')
    price_quarter = fields.Float('Price, 3 months')
    price_year = fields.Float('Price, 12 months')
    jobs_per_month = fields.Integer('Open jobs per 30 days')
    unlocks_per_month = fields.Integer('Shortlists per 30 days')
    users = fields.Integer(default=1)
    is_free = fields.Boolean()
    highlight = fields.Boolean('Most popular')
    contact_sales = fields.Boolean(help='Shown with a "Talk to us" button instead of online payment.')

    _code_uniq = models.Constraint('unique(code)', 'Plan code must be unique.')

    def price_for(self, months):
        self.ensure_one()
        field = PERIODS.get(int(months))
        if not field:
            raise UserError('Choose 1, 3 or 12 months.')
        return self[field]

    def to_api(self):
        self.ensure_one()
        return {
            'code': self.code, 'name': self.name, 'currency': self.currency,
            'prices': {str(m): self[f] for m, f in PERIODS.items()},
            'jobs_per_month': self.jobs_per_month, 'unlocks_per_month': self.unlocks_per_month,
            'users': self.users, 'free': self.is_free, 'highlight': self.highlight,
            'contact_sales': self.contact_sales,
        }


class JabjobSubscription(models.Model):
    _name = 'jabjob.subscription'
    _description = 'Employer plan subscription'
    _order = 'date_end desc, id desc'

    employer_id = fields.Many2one('res.partner', required=True, index=True, ondelete='cascade')
    plan_id = fields.Many2one('jabjob.plan', required=True)
    date_start = fields.Datetime(required=True, default=fields.Datetime.now)
    date_end = fields.Datetime(required=True, index=True)
    payment_id = fields.Many2one('jabjob.payment')
    note = fields.Char()

    @api.model
    def current(self, employer):
        now = fields.Datetime.now()
        return self.sudo().search([('employer_id', '=', employer.id), ('date_start', '<=', now),
                                   ('date_end', '>', now)], limit=1, order='date_end desc')

    @api.model
    def plan_of(self, employer):
        sub = self.current(employer)
        if sub:
            return sub.plan_id
        return self.env['jabjob.plan'].sudo().search([('is_free', '=', True)], limit=1)

    @api.model
    def usage(self, employer):
        since = fields.Datetime.now() - timedelta(days=30)
        jobs = self.env['hr.job'].sudo().with_context(active_test=False).search_count([
            ('employer_id', '=', employer.id), ('jabjob_published_date', '>=', since)])
        unlocks = self.env['jabjob.swipe'].sudo().search_count([
            ('job_id.employer_id', '=', employer.id), ('direction', '=', 'right'), ('undone', '=', False),
            ('created_applicant', '=', True), ('create_date', '>=', since)])
        return {'jobs': jobs, 'unlocks': unlocks}

    @api.model
    def check_quota(self, employer, what):
        """Raise PlanLimit if ``employer`` cannot open one more job / shortlist one more candidate."""
        if not billing_enforced() or not employer:
            return
        plan = self.plan_of(employer)
        if not plan:
            return
        used = self.usage(employer)
        if what == 'job' and used['jobs'] >= plan.jobs_per_month:
            raise PlanLimit(f'Your {plan.name} plan allows {plan.jobs_per_month} open job(s) every 30 days. '
                            'Choose a bigger plan to open more.')
        if what == 'unlock' and used['unlocks'] >= plan.unlocks_per_month:
            raise PlanLimit(f'Your {plan.name} plan allows {plan.unlocks_per_month} shortlisted candidates every '
                            '30 days. Choose a bigger plan to shortlist more.')

    @api.model
    def extend(self, employer, plan, months, payment=None):
        """Add ``months`` of ``plan``. Same plan: starts when the current one ends; another plan: starts now."""
        now = fields.Datetime.now()
        current = self.current(employer)
        start = current.date_end if current and current.plan_id == plan else now
        if current and current.plan_id != plan:
            current.date_end = now  # switching plans: the new one takes over now
        return self.sudo().create({
            'employer_id': employer.id, 'plan_id': plan.id, 'date_start': start,
            'date_end': start + relativedelta(months=int(months)), 'payment_id': payment.id if payment else False,
        })


class JabjobPayment(models.Model):
    _name = 'jabjob.payment'
    _description = 'Plan payment (Paymob)'
    _order = 'id desc'

    reference = fields.Char(required=True, index=True, copy=False, default=lambda s: 'JJ-' + uuid.uuid4().hex[:12])
    employer_id = fields.Many2one('res.partner', required=True, index=True)
    user_id = fields.Many2one('res.users')
    plan_id = fields.Many2one('jabjob.plan', required=True)
    months = fields.Integer(required=True)
    amount = fields.Float(required=True)
    vat_amount = fields.Float()
    currency = fields.Char(required=True)
    state = fields.Selection([('pending', 'Waiting for payment'), ('paid', 'Paid'), ('failed', 'Failed'),
                              ('refunded', 'Refunded')], default='pending', index=True, required=True)
    paymob_intention_id = fields.Char(index=True)
    paymob_order_id = fields.Char(index=True)
    paymob_transaction_id = fields.Char(index=True)
    paid_date = fields.Datetime()
    error = fields.Char()
    subscription_id = fields.Many2one('jabjob.subscription')

    _reference_uniq = models.Constraint('unique(reference)', 'Payment reference must be unique.')

    @api.model
    def start_checkout(self, employer, user, plan, months, base_url, app_url):
        if plan.is_free or plan.contact_sales:
            raise UserError('This plan is not bought online.')
        price = plan.price_for(months)
        vat_pct = float(os.environ.get('JABJOB_VAT_PERCENT') or 0)
        vat = round(price * vat_pct / 100.0, 2)
        total = price + vat
        pay = self.sudo().create({
            'employer_id': employer.id, 'user_id': user.id, 'plan_id': plan.id, 'months': int(months),
            'amount': total, 'vat_amount': vat, 'currency': plan.currency,
        })
        name = (user.name or employer.name or 'JabJob customer').split()
        email = user.email or employer.email or f'billing+{employer.id}@jabjobs.com'
        billing = {
            'first_name': name[0][:50], 'last_name': (' '.join(name[1:]) or name[0])[:50],
            'email': email, 'phone_number': user.partner_id.phone or employer.phone or '+200000000000',
            'apartment': 'NA', 'floor': 'NA', 'street': 'NA', 'building': 'NA', 'city': 'Cairo',
            'country': 'EG', 'state': 'NA', 'postal_code': 'NA',
        }
        label = f'JabJob {plan.name}, {months} month' + ('s' if int(months) > 1 else '')
        items = [{'name': label[:50], 'amount': int(round(total * 100)), 'description': label, 'quantity': 1}]
        try:
            out = paymob.create_intention(
                int(round(total * 100)), plan.currency, items, billing, pay.reference,
                notification_url=base_url.rstrip('/') + '/api/jabjob/paymob/callback',
                redirection_url=app_url.rstrip('/') + '/employer/plan?ref=' + pay.reference,
                extras={'employer_id': employer.id, 'plan': plan.code, 'months': int(months)})
        except paymob.PaymobError as e:
            pay.write({'state': 'failed', 'error': str(e)[:250]})
            raise UserError(str(e)) from None
        pay.write({'paymob_intention_id': out.get('id'), 'paymob_order_id': str(out.get('intention_order_id') or '')})
        return pay, paymob.checkout_url(out['client_secret'])

    @api.model
    def handle_callback(self, obj):
        """Apply a verified Paymob transaction. Returns the payment or None."""
        order = obj.get('order') if isinstance(obj.get('order'), dict) else {'id': obj.get('order')}
        ref = order.get('merchant_order_id') or (obj.get('payment_key_claims') or {}).get('extra', {}).get('ref')
        pay = self.sudo().search([('reference', '=', ref)], limit=1) if ref else self.browse()
        if not pay and order.get('id'):
            pay = self.sudo().search([('paymob_order_id', '=', str(order['id']))], limit=1)
        if not pay:
            _logger.warning('Paymob callback for unknown order %s / %s', order.get('id'), ref)
            return None
        txn = str(obj.get('id') or '')
        if obj.get('is_refunded') or obj.get('is_voided'):
            if pay.state == 'paid':
                pay.write({'state': 'refunded'})
                if pay.subscription_id:
                    pay.subscription_id.date_end = fields.Datetime.now()
            return pay
        if pay.state == 'paid':
            return pay  # repeated callback
        success = obj.get('success') is True and not obj.get('pending') and not obj.get('error_occured')
        amount_ok = int(obj.get('amount_cents') or 0) == int(round(pay.amount * 100))
        if success and amount_ok:
            sub = self.env['jabjob.subscription'].extend(pay.employer_id, pay.plan_id, pay.months, pay)
            pay.write({'state': 'paid', 'paid_date': fields.Datetime.now(), 'paymob_transaction_id': txn,
                       'subscription_id': sub.id, 'error': False})
            if pay.user_id:
                self.env['jabjob.notification'].notify(
                    pay.user_id.partner_id, 'payment',
                    texts.text('payment', texts.lang_of(pay.user_id.partner_id), plan=pay.plan_id.name,
                               until=fields.Date.to_string(sub.date_end.date())))
        elif not obj.get('pending'):
            reason = 'Amount does not match' if success else (
                (obj.get('data') or {}).get('message') or 'Payment declined')
            pay.write({'state': 'failed', 'paymob_transaction_id': txn, 'error': str(reason)[:250]})
        return pay

    def to_api(self):
        self.ensure_one()
        return {'reference': self.reference, 'plan': self.plan_id.name, 'months': self.months,
                'amount': self.amount, 'vat': self.vat_amount, 'currency': self.currency, 'state': self.state,
                'date': fields.Datetime.to_string(self.paid_date or self.create_date), 'error': self.error or None}
