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
    hidden = fields.Boolean(help='Not listed for employers (e.g. the 10 EGP live payment test plan, '
                                 'listed only with JABJOB_PAYMOB_TEST_PLAN=1).')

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
            ('created_applicant', '=', True), ('used_bonus', '=', False), ('create_date', '>=', since)])
        return {'jobs': jobs, 'unlocks': unlocks}

    @api.model
    def check_quota(self, employer, what):
        """Raise PlanLimit if ``employer`` cannot open one more job / shortlist one more candidate.
        Returns 'bonus' when an extra shortlist (models/viral.py) was used instead of the plan."""
        if not billing_enforced() or not employer:
            return
        plan = self.plan_of(employer)
        if not plan:
            return
        # Count one request at a time per company: several swipes at the same moment would each see the
        # old number and all pass. The second one waits here, fails, and Odoo runs it again.
        self.env.cr.execute('UPDATE res_partner SET write_date = write_date WHERE id = %s', [employer.id])
        if what == 'user':
            people = len(employer.jabjob_team()) + self.env['jabjob.team.invite'].sudo().search_count(
                [('org_id', '=', employer.id), ('state', '=', 'pending')])
            if people >= plan.users:
                raise PlanLimit(f'Your {plan.name} plan is for {plan.users} person(s). '
                                'Choose a bigger plan to add more people.')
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
        start = now
        if current and current.plan_id == plan:
            # after the last renewal already paid for, or two of them would cover the same month
            start = max(self.sudo().search([('employer_id', '=', employer.id), ('plan_id', '=', plan.id),
                                            ('date_end', '>', now)]).mapped('date_end'))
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
    kind = fields.Selection([('plan', 'Employer plan'), ('boost', 'Featured candidate boost')],
                            default='plan', required=True)
    employer_id = fields.Many2one('res.partner', index=True)
    candidate_id = fields.Many2one('jabjob.candidate', index=True, ondelete='set null')
    user_id = fields.Many2one('res.users')
    plan_id = fields.Many2one('jabjob.plan')
    months = fields.Integer()
    boost_days = fields.Integer()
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
        label = f'JabJob {plan.name}, {months} month' + ('s' if int(months) > 1 else '')
        url = pay._open_intention(user, employer, label, base_url,
                                  app_url.rstrip('/') + '/employer/plan?ref=' + pay.reference,
                                  {'employer_id': employer.id, 'plan': plan.code, 'months': int(months)})
        return pay, url

    @api.model
    def boost_offer(self):
        """Price and length of the featured-candidate boost (deploy/.env).

        Candidates use JabJob free for now (Adel, Dec 2026): unless JABJOB_CANDIDATES_FREE=0, the boost
        is free and turned on with one tap. With JABJOB_CANDIDATES_FREE=0, JABJOB_BOOST_PRICE sets the
        price (0 = not sold)."""
        free = os.environ.get('JABJOB_CANDIDATES_FREE', '1').strip() != '0'
        return {'price': 0.0 if free else float(os.environ.get('JABJOB_BOOST_PRICE') or 0),
                'free': free,
                'days': int(os.environ.get('JABJOB_BOOST_DAYS') or 30),
                'currency': (os.environ.get('JABJOB_BOOST_CURRENCY') or 'EGP').strip()}

    @api.model
    def activate_free_boost(self, candidate, user):
        """One tap, no payment: featured for the boost's days. Can be renewed once it has ended."""
        offer = self.boost_offer()
        if not offer['free']:
            raise UserError('The featured boost is paid.')
        if candidate.jabjob_is_featured():
            raise UserError('Your profile is already featured.')
        if not candidate.vesume_ids.filtered(lambda v: v.state == 'published'):
            raise UserError('Publish a Vesume first, so employers have something to watch.')
        candidate.featured_until = fields.Datetime.now() + timedelta(days=offer['days'])
        self.env['jabjob.notification'].notify(
            user.partner_id, 'payment',
            texts.text('boost_free', texts.lang_of(user.partner_id),
                       until=fields.Date.to_string(candidate.featured_until.date())), link='/me')
        return candidate.featured_until

    @api.model
    def start_boost_checkout(self, candidate, user, base_url, app_url):
        offer = self.boost_offer()
        if offer['price'] <= 0:
            raise UserError('The featured boost is not on sale.')
        vat_pct = float(os.environ.get('JABJOB_VAT_PERCENT') or 0)
        vat = round(offer['price'] * vat_pct / 100.0, 2)
        pay = self.sudo().create({
            'kind': 'boost', 'candidate_id': candidate.id, 'user_id': user.id, 'boost_days': offer['days'],
            'amount': offer['price'] + vat, 'vat_amount': vat, 'currency': offer['currency'],
        })
        label = f'JabJob featured profile, {offer["days"]} days'
        url = pay._open_intention(user, user.partner_id, label, base_url,
                                  app_url.rstrip('/') + '/me/boost?ref=' + pay.reference,
                                  {'candidate_id': candidate.id, 'boost_days': offer['days']})
        return pay, url

    def _open_intention(self, user, partner, label, base_url, redirection_url, extras):
        """Create the Paymob intention for this payment; returns the checkout URL."""
        self.ensure_one()
        name = (user.name or partner.name or 'JabJob customer').split()
        email = user.email or partner.email or f'billing+{partner.id}@jabjobs.com'
        billing = {
            'first_name': name[0][:50], 'last_name': (' '.join(name[1:]) or name[0])[:50],
            'email': email, 'phone_number': user.partner_id.phone or partner.phone or '+200000000000',
            'apartment': 'NA', 'floor': 'NA', 'street': 'NA', 'building': 'NA', 'city': 'Cairo',
            'country': 'EG', 'state': 'NA', 'postal_code': 'NA',
        }
        cents = int(round(self.amount * 100))
        items = [{'name': label[:50], 'amount': cents, 'description': label, 'quantity': 1}]
        try:
            out = paymob.create_intention(
                cents, self.currency, items, billing, self.reference,
                notification_url=base_url.rstrip('/') + '/api/jabjob/paymob/callback',
                redirection_url=redirection_url, extras=extras)
        except paymob.PaymobError as e:
            self.write({'state': 'failed', 'error': str(e)[:250]})
            raise UserError(str(e)) from None
        self.write({'paymob_intention_id': out.get('id'), 'paymob_order_id': str(out.get('intention_order_id') or '')})
        return paymob.checkout_url(out['client_secret'])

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
                if pay.kind == 'boost' and pay.candidate_id:
                    pay.candidate_id.featured_until = fields.Datetime.now()
            return pay
        if pay.state in ('paid', 'refunded'):
            return pay  # repeated callback, also one that arrives after the refund
        success = obj.get('success') is True and not obj.get('pending') and not obj.get('error_occured')
        amount_ok = int(obj.get('amount_cents') or 0) == int(round(pay.amount * 100)) and \
            (obj.get('currency') or pay.currency) == pay.currency
        if success and amount_ok and pay.kind == 'boost':
            cand = pay.candidate_id
            now = fields.Datetime.now()
            start = max(cand.featured_until or now, now)
            cand.featured_until = start + timedelta(days=pay.boost_days or 30)
            pay.write({'state': 'paid', 'paid_date': now, 'paymob_transaction_id': txn, 'error': False})
            if pay.user_id:
                self.env['jabjob.notification'].notify(
                    pay.user_id.partner_id, 'payment',
                    texts.text('boost_paid', texts.lang_of(pay.user_id.partner_id),
                               until=fields.Date.to_string(cand.featured_until.date())), link='/me')
        elif success and amount_ok:
            sub = self.env['jabjob.subscription'].extend(pay.employer_id, pay.plan_id, pay.months, pay)
            pay.write({'state': 'paid', 'paid_date': fields.Datetime.now(), 'paymob_transaction_id': txn,
                       'subscription_id': sub.id, 'error': False})
            if pay.user_id:
                self.env['jabjob.notification'].notify(
                    pay.user_id.partner_id, 'payment',
                    texts.text('payment', texts.lang_of(pay.user_id.partner_id), plan=pay.plan_id.name,
                               until=fields.Date.to_string(sub.date_end.date())))
            pay.email_receipt()
        elif not obj.get('pending'):
            reason = 'Amount does not match' if success else (
                (obj.get('data') or {}).get('message') or 'Payment declined')
            pay.write({'state': 'failed', 'paymob_transaction_id': txn, 'error': str(reason)[:250]})
        return pay

    def email_receipt(self, to=None):
        """Email the receipt to the company: everyone on the team with a confirmed email (or ``to``)."""
        from ..services import email as mailer
        self.ensure_one()
        if self.state != 'paid' or not self.employer_id:
            return 0
        org = self.employer_id
        if to:
            people = [(to, texts.lang_of(self.user_id.partner_id))]
        else:
            members = self.env['res.partner'].sudo().search([('id', 'child_of', org.id),
                                                             ('jabjob_email_verified', '=', True)])
            people = [(p.email, texts.lang_of(p)) for p in members if p.email]
        sent = 0
        for address, lang in people:
            item = f'JabJob {self.plan_id.name or ""}, {self.months} month(s)'.replace(' ,', ',')
            body = texts.text('email_receipt', lang, ref=self.reference, item=item,
                              amount=f'{self.amount:,.2f}', currency=self.currency,
                              date=fields.Date.to_string((self.paid_date or self.create_date).date()),
                              company=org.name or '')
            if self.vat_amount:
                body += f' VAT: {self.vat_amount:,.2f} {self.currency}.'
            sent += bool(mailer.send(self.env, address, texts.text('email_receipt_subject', lang, ref=self.reference),
                                     body, link='/employer/plan',
                                     button=texts.text('email_open_app', lang)))
        return sent

    def to_api(self):
        self.ensure_one()
        return {'reference': self.reference, 'kind': self.kind,
                'plan': self.plan_id.name if self.plan_id else 'Featured profile', 'months': self.months,
                'amount': self.amount, 'vat': self.vat_amount, 'currency': self.currency, 'state': self.state,
                'date': fields.Datetime.to_string(self.paid_date or self.create_date), 'error': self.error or None}
