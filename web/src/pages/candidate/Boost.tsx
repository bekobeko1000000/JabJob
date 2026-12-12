import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { CheckCircle2, Eye, Rocket, Sparkles, Star } from 'lucide-react';
import { api, ApiError } from '../../api';
import { useI18n } from '../../i18n';
import { hidePlanSales } from '../../native';
import { PageSkeleton, localTime } from '../../components/ui';

interface BoostInfo {
  offer: { price: number; days: number; currency: string; free?: boolean };
  online_payment: boolean;
  featured_until: string | null;
  payment: { state: 'pending' | 'paid' | 'failed' | 'refunded'; error: string | null } | null;
}

// Candidates are shown first to employers: free for now (one tap); when sold, paid on the website only.
export default function Boost() {
  const { t, lang } = useI18n();
  const [params] = useSearchParams();
  const ref = params.get('ref');
  const [d, setD] = useState<BoostInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const load = () => api<BoostInfo>('/candidate/boost' + (ref ? `?ref=${encodeURIComponent(ref)}` : '')).then(setD);
  useEffect(() => { load(); }, [ref]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!ref || d?.payment?.state !== 'pending') return;
    const id = setTimeout(load, 3000);
    return () => clearTimeout(id);
  }, [ref, d]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!d) return <PageSkeleton />;
  const buy = async () => {
    setBusy(true); setError('');
    try {
      const out = await api<{ checkout_url: string }>('/candidate/boost/checkout', {});
      location.href = out.checkout_url;
    } catch (e) { setError((e as ApiError).message); setBusy(false); }
  };
  const activate = async () => {
    setBusy(true); setError('');
    try { await api('/candidate/boost/free', {}); await load(); } catch (e) { setError((e as ApiError).message); } finally { setBusy(false); }
  };
  const onSale = d.offer.price > 0 && d.online_payment && !hidePlanSales();
  return (
    <div className="page narrow-page boost-page">
      <div className="invite-hero">
        <span className="invite-icon boost-icon"><Rocket size={40} /></span>
        <h1 className="page-title">{t('boost_title')}</h1>
        <p className="muted">{t('boost_intro')}</p>
      </div>
      {d.payment && (
        <div className={'banner ' + (d.payment.state === 'paid' ? 'good' : d.payment.state === 'failed' ? 'bad' : '')}>
          {d.payment.state === 'paid' && t('boost_paid')}
          {d.payment.state === 'pending' && t('plan_waiting')}
          {d.payment.state === 'failed' && `${t('plan_failed')} ${d.payment.error || ''}`}
        </div>
      )}
      {d.featured_until && (
        <div className="card boost-on"><Sparkles size={20} /> {t('featured_until').replace('{date}', localTime(d.featured_until, lang, { day: 'numeric', month: 'long' }))}</div>
      )}
      <div className="list-card">
        <div className="list-row"><span className="row-icon warn"><Star size={19} /></span><span className="row-main"><span className="row-title">{t('boost_b1')}</span></span></div>
        <div className="list-row"><span className="row-icon info"><Eye size={19} /></span><span className="row-main"><span className="row-title">{t('boost_b2')}</span></span></div>
        <div className="list-row"><span className="row-icon good"><CheckCircle2 size={19} /></span><span className="row-main"><span className="row-title">{t('boost_b3')}</span></span></div>
      </div>
      {d.offer.free ? (
        d.featured_until ? <p className="muted small center">{t('boost_free_note')}</p> : (
          <button className="btn primary block boost-buy" disabled={busy} onClick={activate}>
            {t('boost_free_btn').replace('{days}', String(d.offer.days))}
          </button>
        )
      ) : onSale ? (
        <button className="btn primary block boost-buy" disabled={busy} onClick={buy}>
          {(d.featured_until ? t('boost_extend') : t('boost_buy'))
            .replace('{price}', `${d.offer.price} ${d.offer.currency}`).replace('{days}', String(d.offer.days))}
        </button>
      ) : (
        <p className="muted small center">{hidePlanSales() ? t('boost_on_web') : t('boost_not_on_sale')}</p>
      )}
      {error && <p className="error">{error}</p>}
    </div>
  );
}
