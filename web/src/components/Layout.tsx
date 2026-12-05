import type { ReactNode } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { useAuth } from '../auth';
import { useI18n } from '../i18n';

export default function Layout({ children }: { children: ReactNode }) {
  const { me, logout } = useAuth();
  const { t, lang, setLang } = useI18n();
  return (
    <div className="app">
      <header className="topbar">
        <Link to={me ? (me.role === 'employer' ? '/employer' : '/me') : '/'} className="brand">
          <span className="logo">jj</span> JabJob
        </Link>
        <nav>
          {me?.role === 'candidate' && (
            <>
              <NavLink to="/me">{t('my_vesumes')}</NavLink>
              <NavLink to="/me/applications">{t('my_applications')}</NavLink>
            </>
          )}
          {me?.role === 'employer' && <NavLink to="/employer">{t('my_jobs')}</NavLink>}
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
    </div>
  );
}
