import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api, ApiError } from '../../api';
import { useI18n } from '../../i18n';
import { hidePlanSales } from '../../native';
import { PageSkeleton, useToast } from '../../components/ui';

interface Plan {
  code: string;
  name: string;
  currency: string;
  prices: Record<string, number>;
  jobs_per_month: number;
  unlocks_per_month: number;
  users: number;
  free: boolean;
  highlight: boolean;
  contact_sales: boolean;
}
interface Payment {
  reference: string;
  plan: string;
  months: number;
  amount: number;
  currency: string;
  state: 'pending' | 'paid' | 'failed' | 'refunded';
  date: string;
  error: string | null;
}
interface PlanInfo {
  plan: Plan | null;
  until: string | null;
  usage: { jobs: number; unlocks: number };
  bonus_unlocks?: number;
  enforced: boolean;
  online_payment: boolean;
  vat_percent: number;
  sales_whatsapp: string | null;
  plans: Plan[];
  payments: Payment[];
  payment: Payment | null;
}

const money = (n: number, cur: string, lang: string) =>
  new Intl.NumberFormat(lang === 'ar' ? 'ar-EG-u-nu-latn' : 'en-EG', { maximumFractionDigits: 0 }).format(n) + ' ' + (lang === 'ar' && cur === 'EGP' ? 'ج.م' : cur);

export default function EmployerPlan() {
  const { t, lang } = useI18n();
  const [params] = useSearchParams();
  const ref = params.get('ref');
  const [info, setInfo] = useState<PlanInfo | null>(null);
  const [months, setMonths] = useState('1');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const toast = useToast();
  const emailReceipt = async (reference: string) => {
    try {
      const out = await api<{ sent: boolean }>(`/employer/payments/${encodeURIComponent(reference)}/email`, {});
      toast(t(out.sent ? 'receipt_sent' : 'try_again'), out.sent ? 'good' : 'bad');
    } catch (e) { toast((e as ApiError).message, 'bad'); }
  };

  const load = () => api<PlanInfo>('/employer/plan' + (ref ? `?ref=${encodeURIComponent(ref)}` : '')).then(setInfo);
  useEffect(() => {
    load();
  }, [ref]); // eslint-disable-line react-hooks/exhaustive-deps

  // Coming back from Paymob: the confirmation arrives from Paymob's server a moment later.
  useEffect(() => {
    if (!ref || !info || info.payment?.state !== 'pending') return;
    const id = setTimeout(load, 3000);
    return () => clearTimeout(id);
  }, [ref, info]); // eslint-disable-line react-hooks/exhaustive-deps

  const buy = async (plan: Plan) => {
    setError('');
    setBusy(plan.code);
    try {
      const out = await api<{ checkout_url: string }>('/employer/plan/checkout', { plan: plan.code, months: Number(months) });
      window.location.href = out.checkout_url;
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
      setBusy('');
    }
  };

  if (!info) return <PageSkeleton />;
  const current = info.plan;
  const until = info.until ? new Date(info.until).toLocaleDateString(lang === 'ar' ? 'ar-EG-u-nu-latn' : 'en-GB') : null;
  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h2>{t('plan_title')}</h2>
          <div className="muted small">
            {current ? `${current.name}${until ? ` · ${t('plan_until')} ${until}` : ''}` : ''}
          </div>
        </div>
      </div>

      {info.payment && (
        <div className={'banner ' + (info.payment.state === 'paid' ? 'good' : info.payment.state === 'failed' ? 'bad' : '')}>
          {info.payment.state === 'paid' && t('plan_paid')}
          {info.payment.state === 'pending' && t('plan_waiting')}
          {info.payment.state === 'failed' && `${t('plan_failed')} ${info.payment.error || ''}`}
        </div>
      )}

      {current && (
        <div className="card usage">
          <div>
            <strong>{info.usage.jobs} / {current.jobs_per_month}</strong>
            <span className="muted small"> {t('plan_jobs_used')}</span>
          </div>
          <div>
            <strong>{info.usage.unlocks} / {current.unlocks_per_month}</strong>
            <span className="muted small"> {t('plan_unlocks_used')}</span>
          </div>
          {!!info.bonus_unlocks && (
            <div><Link className="link small" to="/invite">{t('bonus_unlocks_left').replace('{n}', String(info.bonus_unlocks))}</Link></div>
          )}
          {!info.enforced && <div className="muted small">{t('plan_not_enforced')}</div>}
        </div>
      )}

      {!hidePlanSales() && (<>
      <div className="segmented" role="tablist">
        {['1', '3', '12'].map((m) => (
          <button key={m} role="tab" aria-selected={months === m} className={months === m ? 'on' : ''} onClick={() => setMonths(m)}>
            {t(m === '1' ? 'plan_1m' : m === '3' ? 'plan_3m' : 'plan_12m')}
          </button>
        ))}
      </div>

      <div className="grid plans">
        {info.plans.filter((p) => !p.free).map((p) => {
          const price = p.prices[months];
          const isCurrent = current?.code === p.code;
          return (
            <div key={p.code} className={'card plan' + (p.highlight ? ' highlight' : '') + (isCurrent ? ' current' : '')}>
              {p.highlight && <span className="tag good">{t('plan_popular')}</span>}
              <h3>{p.name}</h3>
              <div className="price">
                {money(price, p.currency, lang)}
                <span className="muted small"> / {t(months === '1' ? 'plan_1m' : months === '3' ? 'plan_3m' : 'plan_12m')}</span>
              </div>
              {months !== '1' && (
                <div className="muted small">{money(price / Number(months), p.currency, lang)} {t('plan_per_month')}</div>
              )}
              <ul>
                <li>{t('plan_jobs')}: <strong>{p.jobs_per_month}</strong></li>
                <li>{t('plan_unlocks')}: <strong>{p.unlocks_per_month}</strong></li>
                <li>{t('plan_users')}: <strong>{p.users}</strong></li>
              </ul>
              {p.contact_sales || !info.online_payment ? (
                <a className="btn block" target="_blank" rel="noreferrer" href={`https://wa.me/${info.sales_whatsapp || ''}?text=${encodeURIComponent('JabJob ' + p.name)}`}>{t('plan_contact')}</a>
              ) : (
                <button className="btn primary block" disabled={!!busy} onClick={() => buy(p)}>
                  {busy === p.code ? '…' : isCurrent ? t('plan_renew') : t('plan_choose')}
                </button>
              )}
            </div>
          );
        })}
      </div>
      {info.vat_percent > 0 && <p className="muted small">{t('plan_vat').replace('{n}', String(info.vat_percent))}</p>}
      </>)}
      {error && <p className="error">{error}</p>}

      {info.payments.length > 0 && (
        <>
          <h3>{t('plan_history')}</h3>
          <div className="card">
            {info.payments.map((p) => (
              <div key={p.reference} className="row between small payment-row">
                <span>{new Date(p.date.replace(' ', 'T') + 'Z').toLocaleDateString(lang === 'ar' ? 'ar-EG-u-nu-latn' : 'en-GB')}</span>
                <span>{p.plan} · {p.months} {t('plan_months_short')}</span>
                <span>{money(p.amount, p.currency, lang)}</span>
                <span className={'tag ' + (p.state === 'paid' ? 'good' : p.state === 'failed' ? 'bad' : 'muted')}>{t('pay_' + p.state as never)}</span>
                {p.state === 'paid' && <button className="link" onClick={() => emailReceipt(p.reference)}>{t('email_receipt')}</button>}
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
