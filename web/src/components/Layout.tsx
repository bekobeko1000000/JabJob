import type { ReactNode } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { api } from '../api';
import { hidePlanSales } from '../native';
import { useAuth } from '../auth';
import { useI18n } from '../i18n';
import { LogoMark, Wordmark } from './Logo';

type Tab = { to: string; icon: string; label: string; end?: boolean };

export default function Layout({ children }: { children: ReactNode }) {
  const { me, refresh } = useAuth();
  const nav = useNavigate();
  // One phone, both sides: an employer can try the candidate side and back.
  const other = me?.role === 'candidate' ? 'employer' : me?.role === 'employer' ? 'candidate' : null;
  const switchRole = async () => {
    if (!other) return;
    if (!me?.other_role_ready) return nav(`/switch?to=${other}`);
    await api('/auth/role', { role: other });
    const now = await refresh();
    nav(now?.role === 'employer' ? '/employer' : now?.onboarded ? '/me' : '/me/profile?welcome=1');
  };
  const { t, lang, setLang } = useI18n();
  const { pathname } = useLocation();
  // Full-screen tasks (swiping, recording, answering) hide the bottom tabs on phones.
  const focus = /\/deck$|\/vesume\/new$|\/answer$/.test(pathname);
  const tabs: Tab[] =
    me?.role === 'candidate'
      ? [
          { to: '/jobs', icon: '🔎', label: t('find_jobs') },
          { to: '/me', icon: '🎥', label: t('my_vesumes'), end: true },
          { to: '/me/applications', icon: '📋', label: t('my_applications') },
          { to: '/me/profile', icon: '🏷️', label: t('my_tags') },
        ]
      : me?.role === 'employer'
        ? [{ to: '/employer', icon: '💼', label: t('my_jobs'), end: true }, { to: '/employer/jobs/new', icon: '💬', label: t('new_job') }, ...(hidePlanSales() ? [] : [{ to: '/employer/plan', icon: '💳', label: t('plan_menu') }])]
        : [];
  return (
    <div className={'app' + (tabs.length && !focus ? ' has-tabs' : '')}>
      <header className="topbar">
        <Link to={me ? (me.role === 'employer' ? '/employer' : '/me') : '/'} className="brand">
          <LogoMark size={30} />
          <Wordmark height={17} />
        </Link>
        <nav className="top-nav">
          {tabs.map((x) => (
            <NavLink key={x.to} to={x.to} end={x.end}>{x.label}</NavLink>
          ))}
        </nav>
        <div className="topbar-right">
          <button className="link" onClick={() => setLang(lang === 'en' ? 'ar' : 'en')}>
            {lang === 'en' ? 'عربي' : 'English'}
          </button>
          {other && (
            <button className="link switch" onClick={switchRole} title={t(other === 'employer' ? 'switch_to_employer' : 'switch_to_candidate')}>
              ⇄ {t(other === 'employer' ? 'employer_short' : 'candidate_short')}
            </button>
          )}
          {me && (
            <NavLink className="link" to="/account">
              {t('account')}
            </NavLink>
          )}
        </div>
      </header>
      <main>{children}</main>
      {tabs.length > 0 && !focus && (
        <nav className="tabbar">
          {tabs.map((x) => (
            <NavLink key={x.to} to={x.to} end={x.end}>
              <span className="tab-icon">{x.icon}</span>
              <span>{x.label}</span>
            </NavLink>
          ))}
        </nav>
      )}
    </div>
  );
}
