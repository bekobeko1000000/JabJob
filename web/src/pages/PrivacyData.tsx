import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download, Send, ShieldCheck, Trash2 } from 'lucide-react';
import { api, ApiError } from '../api';
import { useAuth } from '../auth';
import { useI18n } from '../i18n';
import { PURPOSE_TEXT, type Purpose } from '../components/Consent';
import { PageSkeleton } from '../components/ui';

interface ConsentRow { purpose: Purpose; required: boolean; granted: boolean; date: string | null }
interface State { version: string; missing: Purpose[]; consents: ConsentRow[] }

/** "Privacy and your data": the person's PDPL rights in one place. See your consents and change the
 *  optional ones, download everything we hold, ask for a correction, or delete the account. */
export default function PrivacyData() {
  const { me, refresh } = useAuth();
  const { t, lang } = useI18n();
  const [state, setState] = useState<State | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState('');
  const [kind, setKind] = useState('correct');
  const [details, setDetails] = useState('');
  const [sent, setSent] = useState('');

  useEffect(() => { api<State>('/privacy/consents').then(setState).catch((e) => setError(String(e))); }, []);
  if (!me) return null;
  if (!state) return <PageSkeleton />;

  const run = async (key: string, fn: () => Promise<void>) => {
    setBusy(key);
    setError('');
    try { await fn(); } catch (e) { setError(e instanceof ApiError ? e.message : String(e)); } finally { setBusy(''); }
  };
  const toggle = (row: ConsentRow) => run(row.purpose, async () => {
    if (row.purpose === 'video' && row.granted && !window.confirm(t('withdraw_video_warn'))) return;
    setState(await api<State>('/privacy/consents', { choices: { [row.purpose]: !row.granted } }));
    await refresh();
  });
  const download = () => run('export', async () => {
    const data = await api('/privacy/export');
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `jabjob-my-data-${new Date().toISOString().slice(0, 10)}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  });
  const sendRequest = () => run('request', async () => {
    const out = await api<{ due: string }>('/privacy/request', { kind, details });
    setDetails('');
    setSent(t('request_sent').replace('{due}', new Date(out.due).toLocaleDateString(lang === 'ar' ? 'ar-EG-u-nu-latn' : 'en-GB')));
  });

  return (
    <div className="page narrow-page privacy-data">
      <h2><ShieldCheck size={22} /> {t('privacy_data')}</h2>
      <p className="muted">{t('privacy_data_lead')}</p>

      <h4 className="section-label">{t('consents_title')}</h4>
      <div className="list-card">
        {state.consents.map((row) => (
          <label key={row.purpose} className="list-row consent-row">
            <span className="row-main">
              <span className="row-title">{t(PURPOSE_TEXT[row.purpose])}</span>
              <span className="row-sub">
                {row.required ? t('consent_required_tag') : t('consent_optional_tag')}
                {row.date && ` · ${t('consent_given_on')} ${new Date(row.date.replace(' ', 'T') + 'Z').toLocaleDateString(lang === 'ar' ? 'ar-EG-u-nu-latn' : 'en-GB')}`}
              </span>
            </span>
            <input type="checkbox" className="switch" checked={row.granted} disabled={!!busy || (row.required && row.purpose !== 'video')}
              onChange={() => toggle(row)} aria-label={t(PURPOSE_TEXT[row.purpose])} />
          </label>
        ))}
      </div>
      <p className="muted small">{t('consent_required_note')}</p>

      <h4 className="section-label">{t('download_data')}</h4>
      <div className="card">
        <p className="muted small">{t('download_data_sub')}</p>
        <button className="btn block" onClick={download} disabled={!!busy}><Download size={18} /> {t('download_data')}</button>
      </div>

      <h4 className="section-label">{t('request_title')}</h4>
      <form className="card" onSubmit={(e) => (e.preventDefault(), sendRequest())}>
        <label>
          {t('request_kind')}
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="correct">{t('request_kind_correct')}</option>
            <option value="object">{t('request_kind_object')}</option>
            <option value="complaint">{t('request_kind_complaint')}</option>
          </select>
        </label>
        <label>
          {t('request_details')}
          <textarea value={details} onChange={(e) => setDetails(e.target.value)} rows={3} required maxLength={2000} />
        </label>
        <button className="btn primary block" disabled={!!busy}><Send size={18} /> {t('request_send')}</button>
        {sent && <p className="good small">{sent}</p>}
      </form>

      <div className="card danger-zone">
        <h3><Trash2 size={18} /> {t('delete_account')}</h3>
        <p className="muted small">{t(me?.role === 'employer' ? 'delete_account_info_emp' : 'delete_account_info')}</p>
        <Link className="btn danger" to="/account#delete">{t('delete_account')}</Link>
      </div>

      {error && <p className="error">{error}</p>}
      <p className="muted small">{t('privacy_contact')} <Link to="/privacy">{t('privacy')}</Link></p>
    </div>
  );
}
