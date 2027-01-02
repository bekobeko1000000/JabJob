import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Bell, Briefcase, Layers, ClipboardList, House, LayoutDashboard, MessageCircle, Building2, Search, User,
  ChevronLeft, Languages, RefreshCw, Plus, Video,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { useAuth, useUnreachable } from '../auth';
import { useI18n, type Key } from '../i18n';
import { haptic } from '../theme';
import { Avatar, RefreshContext } from './ui';
import { Logo, LogoMark, Wordmark } from './Logo';
import SideTag, { sideOf } from './SideTag';

type Tab = { to: string; icon: LucideIcon; label: Key; end?: boolean; badge?: number; center?: boolean };

export function tabsFor(role: string | undefined): Tab[] {
  // Five tabs with the main action (record / post) in the middle; messages live in the top bar.
  if (role === 'candidate')
    return [
      { to: '/me', icon: House, label: 'tab_home', end: true },
      { to: '/jobs', icon: Search, label: 'find_jobs' },
      { to: '/me/record', icon: Video, label: 'tab_record', center: true },
      { to: '/me/applications', icon: ClipboardList, label: 'tab_applications' },
      { to: '/me/profile', icon: User, label: 'tab_profile' },
    ];
  if (role === 'employer')
    return [
      { to: '/employer', icon: LayoutDashboard, label: 'tab_dashboard', end: true },
      { to: '/employer/jobs', icon: Briefcase, label: 'my_jobs', end: true },
      { to: '/employer/jobs/new', icon: Plus, label: 'tab_post', center: true },
      { to: '/employer/talent', icon: Layers, label: 'tab_talent' },
      { to: '/employer/company', icon: Building2, label: 'tab_company' },
    ];
  return [];
}

// Full-screen tasks (swiping, recording, answering, a chat, a job's slides) hide the bottom tabs on phones.
const FOCUS = /\/deck$|^\/employer\/jobs\/\d+\/chat$|\/vesume\/new$|\/answer$|\/interview$|^\/messages\/\d+|^\/employer\/interviews\/\d+|^\/i\//;
// Screens with a header of their own: on phones the app bar steps aside so there is only one.
const BARE = /\/deck$|^\/messages\/\d+/;
// Pages where pulling down must not reload (own gestures or unsaved input).
const NO_PULL = /^\/employer\/interviews\/\d+|^\/i\/|\/deck$|\/vesume\/new$|\/answer$|\/interview$|\/chat$|\/jobs\/new$|^\/messages\/\d+|\/pipeline$/;

export default function Layout({ children }: { children: ReactNode }) {
  const { me, unread, unreadChats, known, unknown } = useAuth();
  const { t, lang, setLang } = useI18n();
  const unreachable = useUnreachable();
  const { pathname, search } = useLocation();
  const focus = FOCUS.test(pathname);
  const tabs = tabsFor(me?.role);
  const side = sideOf(pathname, search, me?.role);
  const nav = useNavigate();
  const home = me ? (me.role === 'employer' ? '/employer' : '/me') : '/';
  // Every screen that is not a tab itself gets a way back in place of the logo (phones)
  const inner = pathname !== '/' && pathname !== home && !tabs.some((x) => x.to === pathname);
  const back = () => ((window.history.state?.idx ?? 0) > 0 ? nav(-1) : nav(home));
  const [refreshKey, setRefreshKey] = useState(0);
  const reloadPage = useCallback(() => setRefreshKey((k) => k + 1), []);
  const pull = usePullToRefresh(!NO_PULL.test(pathname), () => {
    haptic(15);
    reloadPage();
  });

  // A new screen starts at the top, like in a native app
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  // Moving between tabs slides the page in from the side of the tab you tapped (phone-app feel)
  const tabIndex = tabs.findIndex((x) => (x.end ? pathname === x.to : pathname === x.to || pathname.startsWith(x.to + '/')));
  const lastTab = useRef(tabIndex);
  const slide = tabIndex >= 0 && lastTab.current >= 0 && tabIndex !== lastTab.current
    ? (tabIndex > lastTab.current ? ' slide-next' : ' slide-prev') : '';
  useEffect(() => {
    if (tabIndex >= 0) lastTab.current = tabIndex;
  }, [tabIndex]);

  // Start page, not known yet who is signed in: the logo stays, exactly as the installed app's
  // launch screen left it (Opening.tsx), so a signed-in person never sees the signed-out page.
  if (pathname === '/' && !known && !unknown && !unreachable) {
    return (
      <div className="launch still" role="status">
        <Logo width={200} />
        <p className="launch-tag">{t('tagline')}</p>
      </div>
    );
  }

  return (
    <div className={'app' + (tabs.length && !focus ? ' has-tabs' : '') + (focus ? ' focus-mode' : '')
      + (inner ? ' inner' : '') + (BARE.test(pathname) ? ' bare' : '') + (me ? ' role-' + me.role : '')}>
      <header className="topbar">
        {inner && (
          <button type="button" className="icon-btn topbar-back" onClick={back} aria-label={t('back')}>
            <ChevronLeft size={26} className="flip-rtl" />
          </button>
        )}
        <Link to={home} className="brand" aria-label="JabJob">
          <LogoMark size={30} />
          <Wordmark height={17} />
        </Link>
        {side && <SideTag side={side} />}
        <nav className="top-nav">
          {tabs.map((x) => (
            <NavLink key={x.to} to={x.to} end={x.end}>
              <x.icon size={17} />
              {t(x.label)}
              {!!x.badge && <span className="dot-badge">{x.badge}</span>}
            </NavLink>
          ))}
        </nav>
        <div className="topbar-right">
          <button className={'icon-btn lang-btn' + (me ? ' signed' : '')} onClick={() => setLang(lang === 'en' ? 'ar' : 'en')} title={lang === 'en' ? 'عربي' : 'English'}>
            <Languages size={20} />
            <span className="icon-btn-text">{lang === 'en' ? 'عربي' : 'EN'}</span>
          </button>
          {me && (
            <NavLink to="/messages" className="icon-btn bell" title={t('tab_messages')} aria-label={t('tab_messages')}>
              <MessageCircle size={21} />
              {unreadChats > 0 && <span className="badge">{unreadChats > 99 ? '99+' : unreadChats}</span>}
            </NavLink>
          )}
          {me && (
            <NavLink to="/inbox" className="icon-btn bell" title={t('notifications')} aria-label={t('notifications')}>
              <Bell size={21} />
              {unread > 0 && <span className="badge">{unread > 99 ? '99+' : unread}</span>}
            </NavLink>
          )}
          {me ? (
            <NavLink to="/account" className="avatar-btn" title={t('account')} aria-label={t('account')}>
              <Avatar name={me.name} src={me.photo_url} size={32} />
            </NavLink>
          ) : known && (
            <Link to="/login" className="btn small-btn primary">{t('sign_in')}</Link>
          )}
        </div>
      </header>
      {unreachable && (
        <div className="offline-bar" role="alert">
          <span>{t('no_connection')}</span>
          <button type="button" className="link" onClick={() => window.location.reload()}>{t('retry')}</button>
        </div>
      )}
      {pull.distance > 0 && (
        <div className="pull-indicator" style={{ height: pull.distance }}>
          <RefreshCw size={20} className={pull.ready ? 'ready' : ''} style={{ transform: `rotate(${pull.distance * 3}deg)` }} />
        </div>
      )}
      <main key={refreshKey}>
        <RefreshContext.Provider value={reloadPage}>
          <div className={'page-anim' + slide} key={pathname}>{children}</div>
        </RefreshContext.Provider>
      </main>
      {tabs.length > 0 && !focus && (
        <nav className="tabbar icon-tabs" aria-label="JabJob">
          {tabs.map((x) => (
            <NavLink key={x.to} to={x.to} end={x.end} className={x.center ? 'center' : undefined} aria-label={t(x.label)} title={t(x.label)}
              onClick={() => haptic(x.center ? 14 : 8)}>
              <span className="tab-icon">
                <x.icon size={x.center ? 24 : 26} strokeWidth={x.center ? 2.4 : 2} />
                {!!x.badge && <span className="badge">{x.badge}</span>}
              </span>
              <span className="tab-label">{t(x.label)}</span>
            </NavLink>
          ))}
        </nav>
      )}
    </div>
  );
}

/** Pull down at the top of a page to reload it (phones). */
function usePullToRefresh(enabled: boolean, onRefresh: () => void) {
  const [distance, setDistance] = useState(0);
  const start = useRef<number | null>(null);
  const dist = useRef(0);
  const cb = useRef(onRefresh);
  cb.current = onRefresh;
  useEffect(() => {
    if (!enabled) return;
    const down = (e: TouchEvent) => {
      start.current = window.scrollY <= 0 && e.touches.length === 1 ? e.touches[0].clientY : null;
    };
    const move = (e: TouchEvent) => {
      if (start.current === null) return;
      const dy = e.touches[0].clientY - start.current;
      if (dy <= 0 || window.scrollY > 0) {
        if (dist.current) setDistance((dist.current = 0));
        return;
      }
      dist.current = Math.min(90, dy * 0.45);
      setDistance(dist.current);
    };
    const up = () => {
      if (dist.current > 60) cb.current();
      start.current = null;
      dist.current = 0;
      setDistance(0);
    };
    window.addEventListener('touchstart', down, { passive: true });
    window.addEventListener('touchmove', move, { passive: true });
    window.addEventListener('touchend', up);
    return () => {
      window.removeEventListener('touchstart', down);
      window.removeEventListener('touchmove', move);
      window.removeEventListener('touchend', up);
    };
  }, [enabled]);
  return { distance, ready: distance > 60 };
}
