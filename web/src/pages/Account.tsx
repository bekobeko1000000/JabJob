import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowLeftRight, Bell, ChevronRight, FileText, Gift, Languages, LogOut, Moon, Shield, Sun, SunMoon, Trash2,
} from 'lucide-react';
import { api, ApiError } from '../api';
import { useAuth } from '../auth';
import { useI18n } from '../i18n';
import { useTheme, type ThemeChoice } from '../theme';
import { Avatar } from '../components/ui';
import EmailSettings from '../components/EmailSettings';

export default function Account() {
  const { me, logout, refresh } = useAuth();
  const { t, lang, setLang } = useI18n();
  const { choice, setChoice } = useTheme();
  const nav = useNavigate();
  const [confirm, setConfirm] = useState('');
  const [open, setOpen] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  if (!me) return null;

  const other = me.role === 'candidate' ? 'employer' : me.role === 'employer' ? 'candidate' : null;
  const switchRole = async () => {
    if (!other) return;
    if (!me.other_role_ready) return nav(`/switch?to=${other}`);
    await api('/auth/role', { role: other });
    const now = await refresh();
    nav(now?.role === 'employer' ? '/employer' : now?.onboarded ? '/me' : '/me/profile?welcome=1');
  };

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

  const themes: [ThemeChoice, typeof Sun, string][] = [
    ['auto', SunMoon, t('theme_auto')],
    ['light', Sun, t('theme_light')],
    ['dark', Moon, t('theme_dark')],
  ];

  return (
    <div className="page narrow-page">
      <div className="profile-head">
        <Avatar name={me.name} src={me.photo_url} size={64} />
        <div>
          <h2>{me.name}</h2>
          <div className="muted"><bdi dir="ltr">{me.phone}</bdi></div>
          {me.company && <div className="muted">{me.company.name}</div>}
          <span className="tag">{t(me.role === 'employer' ? 'employer_short' : 'candidate_short')}</span>
        </div>
      </div>

      <h4 className="section-label">{t('appearance')}</h4>
      <div className="segmented full">
        {themes.map(([k, Icon, label]) => (
          <button key={k} className={choice === k ? 'on' : ''} onClick={() => setChoice(k)}>
            <Icon size={16} /> {label}
          </button>
        ))}
      </div>

      <EmailSettings />

      <h4 className="section-label">{t('settings')}</h4>
      <div className="list-card">
        <button className="list-row" onClick={() => setLang(lang === 'en' ? 'ar' : 'en')}>
          <span className="row-icon info"><Languages size={19} /></span>
          <span className="row-main"><span className="row-title">{t('language')}</span></span>
          <span className="row-meta">{lang === 'en' ? 'English' : 'عربي'}</span>
        </button>
        {other && (
          <button className="list-row" onClick={switchRole}>
            <span className="row-icon violet"><ArrowLeftRight size={19} /></span>
            <span className="row-main">
              <span className="row-title">{t(other === 'employer' ? 'switch_to_employer_short' : 'switch_to_candidate_short')}</span>
              <span className="row-sub">{t('switch_intro_short')}</span>
            </span>
            <ChevronRight size={18} className="chev" />
          </button>
        )}
        <Link className="list-row" to="/inbox">
          <span className="row-icon brand"><Bell size={19} /></span>
          <span className="row-main"><span className="row-title">{t('notifications')}</span></span>
          <ChevronRight size={18} className="chev" />
        </Link>
        <Link className="list-row" to="/invite">
          <span className="row-icon good"><Gift size={19} /></span>
          <span className="row-main">
            <span className="row-title">{t('invite_friends')}</span>
            <span className="row-sub">{t('invite_friends_sub')}</span>
          </span>
          <ChevronRight size={18} className="chev" />
        </Link>
        <Link className="list-row" to="/account/privacy">
          <span className="row-icon good"><Shield size={19} /></span>
          <span className="row-main">
            <span className="row-title">{t('privacy_data')}</span>
            <span className="row-sub">{t('privacy_data_sub')}</span>
          </span>
          <ChevronRight size={18} className="chev" />
        </Link>
        <Link className="list-row" to="/privacy">
          <span className="row-icon"><Shield size={19} /></span>
          <span className="row-main"><span className="row-title">{t('privacy')}</span></span>
          <ChevronRight size={18} className="chev" />
        </Link>
        <Link className="list-row" to="/terms">
          <span className="row-icon"><FileText size={19} /></span>
          <span className="row-main"><span className="row-title">{t('terms')}</span></span>
          <ChevronRight size={18} className="chev" />
        </Link>
        <button className="list-row" onClick={async () => { await logout(); nav('/', { replace: true }); }}>
          <span className="row-icon"><LogOut size={19} /></span>
          <span className="row-main"><span className="row-title">{t('sign_out')}</span></span>
        </button>
      </div>

      <div className="card danger-zone" id="delete">
        <h3><Trash2 size={18} /> {t('delete_account')}</h3>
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
