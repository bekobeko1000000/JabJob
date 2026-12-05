import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api, ApiError } from '../api';
import { useAuth } from '../auth';
import { useI18n } from '../i18n';

export default function Account() {
  const { me, logout } = useAuth();
  const { t, lang, setLang } = useI18n();
  const nav = useNavigate();
  const [confirm, setConfirm] = useState('');
  const [open, setOpen] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  if (!me) return null;

  const del = async () => {
    setBusy(true);
    setError('');
    try {
      await api('/auth/delete-account', { confirm: 'DELETE' });
      window.location.replace('/');
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
      setBusy(false);
    }
  };

  return (
    <div className="page narrow-page">
      <h2>{t('account')}</h2>
      <div className="card">
        <div><strong>{me.name}</strong></div>
        <div className="muted"><bdi dir="ltr">{me.phone}</bdi></div>
        {me.company && <div className="muted">{me.company.name}</div>}
      </div>
      <div className="card stack">
        <button className="btn block" onClick={() => setLang(lang === 'en' ? 'ar' : 'en')}>
          {lang === 'en' ? 'عربي' : 'English'}
        </button>
        <button className="btn block" onClick={async () => { await logout(); nav('/', { replace: true }); }}>
          {t('sign_out')}
        </button>
        <div className="row between small">
          <Link to="/privacy">{t('privacy')}</Link>
          <Link to="/terms">{t('terms')}</Link>
        </div>
      </div>
      <div className="card">
        <h3>{t('delete_account')}</h3>
        <p className="muted small">{t('delete_account_info')}</p>
        {!open ? (
          <button className="btn danger" onClick={() => setOpen(true)}>{t('delete_account')}</button>
        ) : (
          <form onSubmit={(e) => (e.preventDefault(), del())}>
            <label>
              {t('delete_type')}
              <input value={confirm} onChange={(e) => setConfirm(e.target.value)} autoFocus dir="ltr" />
            </label>
            <button className="btn danger block" disabled={busy || confirm.trim().toUpperCase() !== 'DELETE'}>
              {t('delete_now')}
            </button>
            <button type="button" className="link" onClick={() => setOpen(false)}>{t('back')}</button>
          </form>
        )}
        {error && <p className="error">{error}</p>}
      </div>
    </div>
  );
}
