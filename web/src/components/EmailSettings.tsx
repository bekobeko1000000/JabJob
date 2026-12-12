import { useEffect, useState } from 'react';
import { Mail } from 'lucide-react';
import { api, ApiError } from '../api';
import { useI18n, tr } from '../i18n';

interface EmailState { email: string; verified: boolean; alerts: boolean }

// Add and confirm an email: used for sign-in, alerts and receipts.
export default function EmailSettings() {
  const { t } = useI18n();
  const [s, setS] = useState<EmailState | null>(null);
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [devCode, setDevCode] = useState('');
  const [sent, setSent] = useState(false);
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    api<EmailState>('/account/email').then((x) => { setS(x); setEmail(x.email); }).catch(() => {});
  }, []);
  if (!s) return null;

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError('');
    try { await fn(); } catch (e) { setError(e instanceof ApiError ? e.message : tr('try_again')); } finally { setBusy(false); }
  };
  const start = () => run(async () => {
    const out = await api<{ debug_code?: string }>('/account/email', { email });
    setDevCode(out.debug_code || '');
    setCode(out.debug_code || '');
    setSent(true);
  });
  const confirm = () => run(async () => {
    const x = await api<EmailState>('/account/email/confirm', { code });
    setS(x); setSent(false); setEditing(false); setCode('');
  });
  const toggle = () => run(async () => setS(await api<EmailState>('/account/email/alerts', { on: !s.alerts })));

  const showForm = editing || !s.verified;
  return (
    <div className="card email-card">
      <h3><Mail size={18} /> {t('email')}</h3>
      {!showForm && (<>
        <p className="email-line"><bdi dir="ltr">{s.email}</bdi> <span className="tag good">{t('email_confirmed')}</span></p>
        <label className="check">
          <input type="checkbox" checked={s.alerts} onChange={toggle} disabled={busy} />
          <span>{t('email_alerts')}</span>
        </label>
        <p className="muted small">{t('email_uses')}</p>
        <button className="link" onClick={() => { setEditing(true); setSent(false); }}>{t('email_change')}</button>
      </>)}
      {showForm && !sent && (
        <form onSubmit={(e) => (e.preventDefault(), start())}>
          <p className="muted small">{t('email_add_help')}</p>
          <input type="email" dir="ltr" autoComplete="email" placeholder="name@company.com" value={email}
            onChange={(e) => setEmail(e.target.value)} required />
          <button className="btn primary block" disabled={busy}>{t('email_send_code')}</button>
          {editing && <button type="button" className="link" onClick={() => setEditing(false)}>{t('back')}</button>}
        </form>
      )}
      {showForm && sent && (
        <form onSubmit={(e) => (e.preventDefault(), confirm())}>
          <p className="muted small">{t('code_sent_email')} <bdi dir="ltr">{email}</bdi></p>
          <input inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} required autoFocus />
          {devCode && <p className="dev-note">{t('dev_code')}: <b>{devCode}</b></p>}
          <button className="btn primary block" disabled={busy || code.length !== 6}>{t('verify')}</button>
          <button type="button" className="link" onClick={() => setSent(false)}>{t('back')}</button>
        </form>
      )}
      {error && <p className="error">{error}</p>}
    </div>
  );
}
