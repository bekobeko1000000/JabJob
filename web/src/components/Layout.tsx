import type { ReactNode } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { useAuth } from '../auth';
import { useI18n } from '../i18n';
import { LogoMark, Wordmark } from './Logo';

type Tab = { to: string; icon: string; label: string; end?: boolean };

export default function Layout({ children }: { children: ReactNode }) {
  const { me, logout } = useAuth();
  const { t, lang, setLang } = useI18n();
  const { pathname } = useLocation();
  // Full-screen tasks (swiping, recording, answering) hide the bottom tabs on phones.
  const focus = /\/deck$|\/vesume\/new$|\/answer$/.test(pathname);
  const tabs: Tab[] =
    me?.role === 'candidate'
      ? [
          { to: '/me', icon: '🎥', label: t('my_vesumes'), end: true },
          { to: '/me/applications', icon: '📋', label: t('my_applications') },
          { to: '/me/profile', icon: '🏷️', label: t('my_tags') },
        ]
      : me?.role === 'employer'
        ? [{ to: '/employer', icon: '💼', label: t('my_jobs'), end: true }, { to: '/employer/jobs/new', icon: '💬', label: t('new_job') }]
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
          {me && (
            <button className="link" onClick={logout}>
              {t('sign_out')}
            </button>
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
