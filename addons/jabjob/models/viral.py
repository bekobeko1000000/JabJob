"""Viral loop (growth plan, Dec 2026): shareable Vesume videos and referral rewards.

Referral rewards. Codes were tracked since the full app (res.partner.jabjob_referred_by_id) but gave
nothing. A reward is now granted when the friend does something real, never just for signing up:

* a friend who is a candidate publishes their first Vesume:
  candidate referrer +7 featured days;
* a friend who is an employer opens their first job:
  candidate referrer +14 featured days, employer referrer +10 extra shortlists,
  and the new employer gets +5 extra shortlists as a welcome;
* a referred employer pays for a plan for the first time:
  employer referrer one free month of their plan (Basic if they are on Free),
  candidate referrer +30 featured days.

Candidates stay free: their rewards are featured days, never money. Each referrer gets at most
JABJOB_REF_MONTHLY_CAP (default 10) rewards per 30 days. Amounts can be changed in deploy/.env.
"""
import logging
import os
import shutil
from datetime import timedelta

import psycopg2

from odoo import api, fields, models, modules
from odoo.exceptions import UserError

from ..services import media, share_video, storage, texts

_logger = logging.getLogger(__name__)


def _env_int(name, default):
    try:
        return int(os.environ.get(name) or default)
    except ValueError:
        return default


def reward_amounts():
    return {
        'cand_vesume_days': _env_int('JABJOB_REF_CANDIDATE_DAYS', 7),
        'cand_employer_days': _env_int('JABJOB_REF_EMPLOYER_DAYS', 14),
        'cand_payment_days': _env_int('JABJOB_REF_PAYMENT_DAYS', 30),
        'emp_unlocks': _env_int('JABJOB_REF_UNLOCKS', 10),
        'welcome_unlocks': _env_int('JABJOB_REF_WELCOME_UNLOCKS', 5),
        'emp_free_months': _env_int('JABJOB_REF_FREE_MONTHS', 1),
        'monthly_cap': _env_int('JABJOB_REF_MONTHLY_CAP', 10),
    }


class ResPartnerViral(models.Model):
    _inherit = 'res.partner'

    jabjob_bonus_unlocks = fields.Integer(
        'Extra shortlists', default=0,
        help='Shortlists on top of the plan, earned with referrals. Used only once the plan\'s own shortlists '
             'for the month are used up.')


class ReferralReward(models.Model):
    _name = 'jabjob.referral.reward'
    _description = 'Referral reward'
    _order = 'id desc'

    beneficiary_id = fields.Many2one('res.partner', required=True, index=True, ondelete='cascade',
                                     help='Who got the reward: the referrer (or the new company, for a welcome).')
    referrer_id = fields.Many2one('res.partner', index=True, ondelete='set null')
    referred_id = fields.Many2one('res.partner', string='Friend who joined', required=True, index=True,
                                  ondelete='cascade')
    trigger = fields.Selection([('first_vesume', 'Friend published a Vesume'),
                                ('first_job', 'Friend opened a job'),
                                ('first_payment', 'Friend paid for a plan'),
                                ('welcome', 'Welcome for joining with a referral')], required=True)
    kind = fields.Selection([('featured_days', 'Featured days'), ('unlocks', 'Extra shortlists'),
                             ('free_month', 'Free month')], required=True)
    amount = fields.Integer(required=True)
    state = fields.Selection([('granted', 'Granted'), ('capped', 'Not granted: monthly limit reached')],
                             default='granted', required=True)
    note = fields.Char()

    _uniq = models.Constraint('unique(beneficiary_id, referred_id, trigger)', 'This reward was already given.')

    # -- events ----------------------------------------------------------------------------
    @api.model
    def on_vesume_published(self, candidate):
        friend = candidate.partner_id
        referrer = friend.jabjob_referred_by_id
        if not referrer or self._candidate_of(referrer) is None:
            return  # only candidates are rewarded for bringing candidates
        self._grant(referrer, friend, 'first_vesume', 'featured_days', reward_amounts()['cand_vesume_days'])

    @api.model
    def on_first_job(self, org):
        friend = self._referred_member(org)
        if not friend:
            return
        amounts = reward_amounts()
        referrer = friend.jabjob_referred_by_id
        if self._is_employer(referrer):
            self._grant(referrer, friend, 'first_job', 'unlocks', amounts['emp_unlocks'])
        elif self._candidate_of(referrer) is not None:
            self._grant(referrer, friend, 'first_job', 'featured_days', amounts['cand_employer_days'])
        self._grant(org, friend, 'welcome', 'unlocks', amounts['welcome_unlocks'], referrer=referrer, capped=False)

    @api.model
    def on_first_payment(self, org):
        friend = self._referred_member(org)
        if not friend:
            return
        amounts = reward_amounts()
        referrer = friend.jabjob_referred_by_id
        if self._is_employer(referrer):
            self._grant(referrer, friend, 'first_payment', 'free_month', amounts['emp_free_months'])
        elif self._candidate_of(referrer) is not None:
            self._grant(referrer, friend, 'first_payment', 'featured_days', amounts['cand_payment_days'])

    # -- helpers ---------------------------------------------------------------------------
    def _referred_member(self, org):
        """The person on this company's team who joined with someone's referral link."""
        if not org:
            return self.env['res.partner']
        team = self.env['res.partner'].sudo().search([('id', 'child_of', org.id),
                                                      ('jabjob_referred_by_id', '!=', False)], limit=1, order='id')
        if team and team.jabjob_referred_by_id.commercial_partner_id == org:
            return self.env['res.partner']  # a colleague invited a colleague: not a new company
        return team

    def _candidate_of(self, partner):
        if not partner or partner.jabjob_role != 'candidate':
            return None
        cand = self.env['jabjob.candidate'].sudo().search([('partner_id', '=', partner.id)], limit=1)
        return cand or None

    def _is_employer(self, partner):
        return bool(partner) and partner.jabjob_role == 'employer' and \
            partner.commercial_partner_id.jabjob_role == 'employer'

    def _grant(self, beneficiary, friend, trigger, kind, amount, referrer=None, capped=True):
        referrer = referrer if referrer is not None else beneficiary
        if amount <= 0 or not beneficiary:
            return self.browse()
        holder = beneficiary.commercial_partner_id if kind in ('unlocks', 'free_month') else beneficiary
        if self.sudo().search_count([('beneficiary_id', '=', holder.id), ('referred_id', '=', friend.id),
                                     ('trigger', '=', trigger)]):
            return self.browse()
        state = 'granted'
        if capped:
            since = fields.Datetime.now() - timedelta(days=30)
            recent = self.sudo().search_count([('referrer_id', '=', referrer.id), ('state', '=', 'granted'),
                                               ('trigger', '!=', 'welcome'), ('create_date', '>=', since)])
            if recent >= reward_amounts()['monthly_cap']:
                state = 'capped'
        rec = self.sudo().create({
            'beneficiary_id': holder.id, 'referrer_id': referrer.id, 'referred_id': friend.id,
            'trigger': trigger, 'kind': kind, 'amount': amount, 'state': state,
        })
        if state == 'granted':
            rec._apply()
        return rec

    def _apply(self):
        self.ensure_one()
        holder = self.beneficiary_id
        lang = texts.lang_of(self.referrer_id if self.trigger != 'welcome' else self.referred_id)
        friend = (self.referred_id.name or '').split(' ')[0] or self.referred_id.name
        if self.kind == 'featured_days':
            cand = self._candidate_of(holder)
            now = fields.Datetime.now()
            cand.featured_until = max(cand.featured_until or now, now) + timedelta(days=self.amount)
            body = texts.text('ref_reward_days', lang, name=friend, days=self.amount,
                              until=fields.Date.to_string(cand.featured_until.date()))
            link = '/invite'
        elif self.kind == 'unlocks':
            holder.sudo().jabjob_bonus_unlocks += self.amount
            key = 'ref_welcome_unlocks' if self.trigger == 'welcome' else 'ref_reward_unlocks'
            body = texts.text(key, lang, name=friend, n=self.amount)
            link = '/employer/plan' if self.trigger == 'welcome' else '/invite'
        else:
            Sub = self.env['jabjob.subscription'].sudo()
            plan = Sub.plan_of(holder)
            if not plan or plan.is_free or plan.contact_sales:
                plan = self.env['jabjob.plan'].sudo().search([('code', '=', 'basic')], limit=1)
            if not plan:
                return
            sub = Sub.extend(holder, plan, self.amount)
            sub.note = f'Referral reward ({self.referred_id.commercial_partner_id.name})'
            body = texts.text('ref_reward_month', lang, name=friend, plan=plan.name,
                              until=fields.Date.to_string(sub.date_end.date()))
            link = '/employer/plan'
        Inbox = self.env['jabjob.inbox'].sudo()
        if self.trigger == 'welcome':
            Inbox.post_employer(holder, 'referral', body, link=link, push=True)
        elif self.kind in ('unlocks', 'free_month'):
            Inbox.post_employer(holder, 'referral', body, link=link, push=True)
        else:
            Inbox.post_partner(holder, 'referral', body, link=link, push=True)

    @api.model
    def summary_for(self, partner):
        """What this person earned with their link, for the Invite friends screen."""
        rewards = self.sudo().search([('referrer_id', '=', partner.id), ('trigger', '!=', 'welcome')])
        granted = rewards.filtered(lambda r: r.state == 'granted')
        return {
            'featured_days': sum(granted.filtered(lambda r: r.kind == 'featured_days').mapped('amount')),
            'unlocks': sum(granted.filtered(lambda r: r.kind == 'unlocks').mapped('amount')),
            'free_months': sum(granted.filtered(lambda r: r.kind == 'free_month').mapped('amount')),
            'rewarded': len(granted),
            'capped': len(rewards) - len(granted),
        }


class SubscriptionBonus(models.Model):
    _inherit = 'jabjob.subscription'

    @api.model
    def check_quota(self, employer, what):
        """Once the plan's shortlists are used up, extra shortlists earned with referrals are used."""
        from .billing import PlanLimit
        try:
            return super().check_quota(employer, what)
        except PlanLimit:
            org = employer.commercial_partner_id if employer else employer
            if what == 'unlock' and org and org.jabjob_bonus_unlocks > 0:
                org.sudo().jabjob_bonus_unlocks -= 1
                return 'bonus'
            raise

    @api.model
    def extend(self, employer, plan, months, payment=None):
        sub = super().extend(employer, plan, months, payment)
        if payment and payment.state != 'paid' and not self.sudo().search_count(
                [('employer_id', '=', employer.id), ('payment_id', '!=', False), ('id', '!=', sub.id)]):
            # first paid plan of this company (the payment is marked paid right after this)
            self.env['jabjob.referral.reward'].sudo().on_first_payment(employer)
        return sub


class HrJobViral(models.Model):
    _inherit = 'hr.job'

    def action_jabjob_publish(self):
        firsts = {job.id: not job.jabjob_published_date for job in self}
        res = super().action_jabjob_publish()
        Reward = self.env['jabjob.referral.reward'].sudo()
        for job in self:
            if firsts[job.id] and job.jabjob_published_date and job.employer_id:
                others = self.sudo().with_context(active_test=False).search_count([
                    ('employer_id', '=', job.employer_id.id), ('jabjob_published_date', '!=', False),
                    ('id', '!=', job.id)])
                if not others:
                    Reward.on_first_job(job.employer_id)
        return res


class VideoShare(models.Model):
    _inherit = 'jabjob.video'

    share_state = fields.Selection([('pending', 'Being made'), ('done', 'Ready'), ('failed', 'Failed')],
                                   copy=False, index=True, string='Share video')
    share_key = fields.Char(copy=False)
    share_attachment_id = fields.Many2one('ir.attachment', copy=False)
    share_url_target = fields.Char('Link on the end card', copy=False)
    share_lang = fields.Char(copy=False)
    share_date = fields.Datetime(copy=False)

    def action_publish(self):
        res = super().action_publish()
        Reward = self.env['jabjob.referral.reward'].sudo()
        for v in self.filtered(lambda x: x.kind == 'vesume' and x.candidate_id):
            if len(v.candidate_id.vesume_ids.filtered(lambda x: x.state == 'published')) == 1:
                Reward.on_vesume_published(v.candidate_id)
        return res

    def request_share_video(self, target_url, lang='en'):
        """Ask for the shareable MP4 of this Vesume (made in the background, a few seconds)."""
        self.ensure_one()
        if self.kind != 'vesume' or self.state != 'published':
            raise UserError('Publish this Vesume first: only published Vesumes can be shared.')
        lang = 'ar' if (lang or '').startswith('ar') else 'en'
        if self.share_state in ('pending', 'done') and self.share_url_target == target_url and \
                self.share_lang == lang and (self.share_date or fields.Datetime.now()) >= \
                (self.processed_date or self.create_date):
            return self
        self.write({'share_state': 'pending', 'share_url_target': target_url, 'share_lang': lang})
        cron = self.env.ref('jabjob.cron_share_videos', raise_if_not_found=False)
        if cron:
            cron.sudo()._trigger()
        return self

    def share_download_url(self):
        self.ensure_one()
        if self.share_state != 'done':
            return None
        if self.storage_backend == 's3' and self.share_key:
            return storage.presign(self.env, 'GET', self.share_key, public=True)
        if self.share_attachment_id:
            return f'/api/jabjob/videos/{self.id}/share.mp4'
        return None

    @api.model
    def _cron_make_share_videos(self, limit=3):
        domain = [('share_state', '=', 'pending'), ('state', '=', 'published')]
        # start from the compressed MP4: wait while the recording is still being compressed
        ready = domain + [('processing_state', 'not in', ('pending', False))]
        for vid in self.sudo().search(ready, limit=limit, order='write_date').ids:
            self.sudo().browse(vid)._make_share_video()
        if self.sudo().search_count(domain):
            later = fields.Datetime.now() + timedelta(seconds=15)
            self.env.ref('jabjob.cron_share_videos')._trigger(at=later)

    def _make_share_video(self):
        self.ensure_one()
        commit = not modules.module.current_test
        if not media.available():
            self.share_state = 'failed'
            return
        work = media.workdir()
        s3 = self.storage_backend == 's3'
        try:
            src = os.path.join(work, 'in')
            if s3:
                storage.download_to(self.env, self.storage_key, src)
            else:
                with open(src, 'wb') as f:
                    f.write(self.attachment_id.sudo().raw)
            cand = self.candidate_id
            lang = self.share_lang or 'en'
            created = self.create_date
            date = created.strftime('%d/%m/%Y') if lang == 'ar' else created.strftime('%-d %b %Y')
            roles = ' · '.join((self.role_id | cand.role_ids)[:2].with_context(
                lang='ar_001' if lang == 'ar' else 'en_US').mapped('name'))
            target = self.share_url_target
            if commit:
                self.env.cr.commit()  # no snapshot held while ffmpeg runs
            out = share_video.compose(src, work, target, recorded_date=date, name=cand.name or '',
                                      roles=roles, lang=lang)
            self.invalidate_recordset()
            if self.state != 'published' or self.share_url_target != target:
                return  # unpublished, or asked again with another link: the next run does it
            vals = {'share_state': 'done', 'share_date': fields.Datetime.now()}
            if s3:
                key = self.storage_key.rsplit('.', 1)[0] + '-share.mp4'
                storage.upload_from(self.env, key, out, 'video/mp4')
                vals['share_key'] = key
            else:
                with open(out, 'rb') as f:
                    data = f.read()
                if self.share_attachment_id:
                    self.share_attachment_id.sudo().unlink()
                att = self.env['ir.attachment'].sudo().create({
                    'name': f'vesume-{self.id}-share.mp4', 'raw': data, 'mimetype': 'video/mp4',
                    'res_model': self._name, 'res_id': self.id})
                vals['share_attachment_id'] = att.id
            self.write(vals)
            if commit:
                self.env.cr.commit()
        except psycopg2.errors.SerializationFailure:
            # the row changed meanwhile (published, compressed): stays pending, done on the next run
            _logger.info('Vesume %s changed while making its share video; will retry', self.id)
            if commit:
                self.env.cr.rollback()
        except Exception:  # noqa: BLE001 - the Vesume itself is untouched
            _logger.exception('Could not make the share video of %s', self.id)
            if commit:
                self.env.cr.rollback()
            self.invalidate_recordset()
            self.share_state = 'failed'
            if commit:
                self.env.cr.commit()
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def action_delete(self):
        for v in self.filtered('share_key'):
            try:
                storage.delete(self.env, v.share_key)
            except Exception:  # noqa: BLE001
                _logger.warning('Could not delete share video %s', v.share_key)
        self.filtered('share_attachment_id').share_attachment_id.sudo().unlink()
        res = super().action_delete()
        self.write({'share_state': False, 'share_key': False, 'share_url_target': False})
        return res
