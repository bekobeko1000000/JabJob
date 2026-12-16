import { useState } from 'react';
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { api, ApiError } from '../api';
import { useAuth } from '../auth';
import { useI18n, tr } from '../i18n';
import { PageSkeleton } from '../components/ui';

/** First switch to the other side of JabJob with the same phone: a company name to post jobs,
 *  or consent to record videos. Later switches happen straight from the top bar. */
export default function SwitchRole() {
  const [params] = useSearchParams();
  const to = params.get('to') === 'employer' ? 'employer' : 'candidate';
  const next = params.get('next');
  const { me, loading, refresh } = useAuth();
  const { t } = useI18n();
  const nav = useNavigate();
  const [company, setCompany] = useState('');
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  if (loading) return <PageSkeleton />;
  if (!me) return <Navigate to="/" replace />;

  const submit = async () => {
    setBusy(true);
    setError('');
    try {
      await api('/auth/role', { role: to, company_name: company, consent, consents: consent ? { video: true } : undefined });
      const now = await refresh();
      if (next && next.startsWith('/')) return nav(next, { replace: true });
      nav(now?.role === 'employer' ? '/employer' : now?.onboarded ? '/me' : '/me/profile?welcome=1', { replace: true });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : tr('try_again'));
      setBusy(false);
    }
  };

  return (
    <div className="card narrow">
      <h2>{to === 'employer' ? t('im_employer') : t('im_candidate')}</h2>
      <p className="muted">{t('switch_intro')}</p>
      <form onSubmit={(e) => (e.preventDefault(), submit())}>
        {to === 'employer' ? (
          <label>
            {t('company_name')}
            <input value={company} onChange={(e) => setCompany(e.target.value)} required autoFocus />
          </label>
        ) : (
          <label className="check">
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} required />
            <span>{t('consent')}</span>
          </label>
        )}
        {error && <p className="error">{error}</p>}
        <button className="btn primary block" disabled={busy}>{t('switch_go')}</button>
      </form>
    </div>
  );
}
