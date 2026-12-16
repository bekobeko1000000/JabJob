import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ShieldCheck } from 'lucide-react';
import { api, ApiError } from '../api';
import { useAuth } from '../auth';
import { useI18n, type Key } from '../i18n';

/** Consent purposes (Egypt PDPL). The words must match CONSENT_TEXTS in addons/jabjob/models/privacy.py:
 *  the server stores the exact words with each consent as proof. */
export type Purpose = 'terms' | 'video' | 'transfer' | 'marketing';
export const PURPOSE_TEXT: Record<Purpose, Key> = {
  terms: 'consent_terms', video: 'consent_video', transfer: 'consent_transfer', marketing: 'consent_marketing',
};
export const REQUIRED: Record<'candidate' | 'employer', Purpose[]> = {
  candidate: ['terms', 'video', 'transfer'],
  employer: ['terms', 'transfer'],
};

/** One checkbox per purpose; required ones must be ticked before the form submits. */
export function ConsentChecks({ purposes, required, value, onChange }: {
  purposes: Purpose[]; required: Purpose[]; value: Partial<Record<Purpose, boolean>>;
  onChange: (v: Partial<Record<Purpose, boolean>>) => void;
}) {
  const { t } = useI18n();
  return (
    <div className="consents">
      {purposes.map((p) => (
        <label key={p} className="check consent-check">
          <input type="checkbox" checked={!!value[p]} required={required.includes(p)}
            onChange={(e) => onChange({ ...value, [p]: e.target.checked })} />
          <span>{t(PURPOSE_TEXT[p])}</span>
        </label>
      ))}
      <p className="muted small">
        <Link to="/privacy" target="_blank">{t('privacy')}</Link> · <Link to="/terms" target="_blank">{t('terms')}</Link>
      </p>
    </div>
  );
}

// Pages a person can open before agreeing: the policy itself, and the way out (delete account).
const OPEN_PATHS = ['/privacy', '/terms', '/support', '/account'];

/** Shown instead of the app when the person has not agreed to the current policy (new version, or
 *  an account from before consent records). Nothing else of the app is reachable until they agree. */
export function ConsentGate({ children }: { children: React.ReactNode }) {
  const { me, refresh } = useAuth();
  const { t } = useI18n();
  const loc = useLocation();
  const [value, setValue] = useState<Partial<Record<Purpose, boolean>>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const missing = (me?.consent_needed || []) as Purpose[];
  if (!me || !missing.length || OPEN_PATHS.some((p) => loc.pathname.startsWith(p))) return <>{children}</>;

  const submit = async () => {
    setBusy(true);
    setError('');
    try {
      await api('/privacy/consents', { choices: value, channel: 'update' });
      await refresh();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  const purposes: Purpose[] = [...missing, ...(missing.includes('marketing') ? [] : ['marketing' as Purpose])];
  return (
    <div className="page narrow-page consent-gate">
      <div className="card">
        <h2><ShieldCheck size={22} /> {t('consent_update_title')}</h2>
        <p className="muted">{t('consent_update_lead')}</p>
        <form onSubmit={(e) => (e.preventDefault(), submit())}>
          <ConsentChecks purposes={purposes} required={missing} value={value} onChange={setValue} />
          {error && <p className="error">{error}</p>}
          <button className="btn primary block" disabled={busy}>{t('consent_update_go')}</button>
        </form>
        <p className="small"><Link to="/account">{t('consent_update_leave')}</Link></p>
      </div>
    </div>
  );
}
