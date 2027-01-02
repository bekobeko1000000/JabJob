// Small shared building blocks: loading placeholders, empty states, toasts, avatars, meters.
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { CircleCheck, CircleAlert, Info } from 'lucide-react';
import { Link } from 'react-router-dom';
import { ApiError, isUnreachable, REACH } from '../api';
import { useI18n } from '../i18n';
import { haptic } from '../theme';

export function Skeleton({ h = 14, w = '100%', r = 8, style }: { h?: number; w?: number | string; r?: number; style?: React.CSSProperties }) {
  return <span className="skeleton" style={{ height: h, width: w, borderRadius: r, ...style }} />;
}

/** Loads the current page again (Layout provides it). */
export const RefreshContext = createContext<() => void>(() => window.location.reload());

/** Grey placeholder shaped like a typical page: a title and a few cards. */
export function PageSkeleton({ cards = 3 }: { cards?: number }) {
  const { t } = useI18n();
  const [failed, setFailed] = useState<ApiError | null>(null);
  const refresh = useContext(RefreshContext);
  // Its request got no answer and the connection is back: ask again. Only a page that has nothing
  // to show yet is still a skeleton, so nothing typed is lost.
  useEffect(() => {
    let lost = isUnreachable();
    const on = () => {
      if (isUnreachable()) lost = true;
      else if (lost) refresh();
    };
    window.addEventListener(REACH, on);
    return () => window.removeEventListener(REACH, on);
  }, [refresh]);
  // The page is still waiting and its request was refused: say so instead of loading for ever.
  // No answer at all (status 0) is the offline bar's job.
  useEffect(() => {
    const onFail = (e: PromiseRejectionEvent) => {
      if (!(e.reason instanceof ApiError) || !e.reason.status) return;
      e.preventDefault();
      setFailed(e.reason);
    };
    window.addEventListener('unhandledrejection', onFail);
    return () => window.removeEventListener('unhandledrejection', onFail);
  }, []);
  if (failed) {
    const gone = failed.status === 404 || failed.status === 403;
    return (
      <div className="page">
        <EmptyState icon={<CircleAlert size={28} />} title={t(gone ? 'page_gone' : 'try_again')} text={gone ? t('page_gone_sub') : undefined}
          action={gone ? <Link className="btn primary" to="/">{t('go_home')}</Link>
            : <button className="btn primary" onClick={() => window.location.reload()}>{t('retry')}</button>} />
      </div>
    );
  }
  return (
    <div className="page-skeleton" aria-busy="true" aria-label="Loading">
      <Skeleton h={28} w="45%" r={10} />
      {Array.from({ length: cards }).map((_, i) => (
        <div className="card" key={i}>
          <div className="row" style={{ flexWrap: 'nowrap' }}>
            <Skeleton h={44} w={44} r={12} />
            <div style={{ flex: 1 }} className="col">
              <Skeleton h={14} w="60%" />
              <Skeleton h={12} w="40%" />
            </div>
          </div>
          <Skeleton h={12} style={{ marginTop: 12 }} />
          <Skeleton h={12} w="80%" style={{ marginTop: 8 }} />
        </div>
      ))}
    </div>
  );
}

export function EmptyState({ icon, title, text, action }: { icon: ReactNode; title: string; text?: string; action?: ReactNode }) {
  return (
    <div className="empty-state">
      <div className="empty-icon">{icon}</div>
      <h3>{title}</h3>
      {text && <p className="muted">{text}</p>}
      {action}
    </div>
  );
}

// Quiet, related tones that sit well on the paper background and keep white initials readable
const TONES = ['#1f3a5f', '#6b4a2f', '#2f5d50', '#7a3b3f', '#4a4478', '#5b5a2e', '#2d5f73', '#6d3f63'];

/** Round photo, or initials on a colour picked from the name. */
export function Avatar({ name, src, size = 40 }: { name: string; src?: string | null; size?: number }) {
  const initials = (name || '?').trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
  let hash = 0;
  for (const ch of name || '') hash = (hash * 31 + ch.charCodeAt(0)) % 9973;
  const style = { width: size, height: size, fontSize: size * 0.38 };
  if (src) return <img className="avatar" src={src} alt="" style={style} loading="lazy" />;
  return (
    <span className="avatar" style={{ ...style, background: TONES[hash % TONES.length] }} aria-hidden>
      {initials}
    </span>
  );
}

/** Circle that fills to ``value`` percent. */
export function ProgressRing({ value, size = 64, stroke = 7, children }: { value: number; size?: number; stroke?: number; children?: ReactNode }) {
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const v = Math.max(0, Math.min(100, value));
  return (
    <span className="ring" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <circle cx={size / 2} cy={size / 2} r={r} strokeWidth={stroke} className="ring-track" fill="none" />
        <circle cx={size / 2} cy={size / 2} r={r} strokeWidth={stroke} className="ring-fill" fill="none"
          strokeDasharray={c} strokeDashoffset={c - (c * v) / 100} strokeLinecap="round"
          transform={`rotate(-90 ${size / 2} ${size / 2})`} />
      </svg>
      <span className="ring-label">{children ?? `${Math.round(v)}%`}</span>
    </span>
  );
}

export function Stat({ icon, label, value, tone, to }: { icon: ReactNode; label: string; value: ReactNode; tone?: 'brand' | 'good' | 'warn' | 'info' | 'violet'; to?: string }) {
  const body = (
    <>
      <span className={'stat-icon ' + (tone || '')}>{icon}</span>
      <span className="stat-value">{value}</span>
      <span className="stat-label">{label}</span>
    </>
  );
  return to ? <a className="stat" href={to}>{body}</a> : <div className="stat">{body}</div>;
}

// ---------------------------------------------------------------- toasts
type ToastKind = 'good' | 'bad' | 'info';
interface ToastItem { id: number; text: string; kind: ToastKind }
const ToastCtx = createContext<(text: string, kind?: ToastKind) => void>(() => {});

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const seq = useRef(0);
  const show = useCallback((text: string, kind: ToastKind = 'good') => {
    const id = ++seq.current;
    setItems((xs) => [...xs.slice(-2), { id, text, kind }]);
    if (kind !== 'info') haptic(kind === 'bad' ? 30 : 12);
    setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), 3200);
  }, []);
  return (
    <ToastCtx.Provider value={show}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((x) => (
          <div key={x.id} className={'toast ' + x.kind}>
            {x.kind === 'good' ? <CircleCheck size={18} /> : x.kind === 'bad' ? <CircleAlert size={18} /> : <Info size={18} />}
            <span>{x.text}</span>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

export const useToast = () => useContext(ToastCtx);

/** Relative time: "now", "5 min", "3 h", "Mon", "12 Dec". */
export function ago(iso: string | null | undefined, lang: string) {
  if (!iso) return '';
  const d = new Date(iso.includes('T') || iso.endsWith('Z') ? iso : iso.replace(' ', 'T') + 'Z');
  const s = (Date.now() - d.getTime()) / 1000;
  const ar = lang === 'ar';
  if (s < 60) return ar ? 'دلوقتي' : 'now';
  if (s < 3600) return ar ? `${Math.floor(s / 60)} د` : `${Math.floor(s / 60)} min`;
  if (s < 86400) return ar ? `${Math.floor(s / 3600)} س` : `${Math.floor(s / 3600)} h`;
  const loc = ar ? 'ar-EG-u-nu-latn' : 'en-GB';
  if (s < 6 * 86400) return d.toLocaleDateString(loc, { weekday: 'short' });
  return d.toLocaleDateString(loc, { day: 'numeric', month: 'short' });
}

/** Server times are naive UTC ("2026-12-05 10:00:00"): show them in the phone's time. */
export function localTime(iso: string | null | undefined, lang: string, opts: Intl.DateTimeFormatOptions = { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) {
  if (!iso) return '';
  const d = new Date(iso.includes('T') ? iso : iso.replace(' ', 'T') + 'Z');
  return d.toLocaleString(lang === 'ar' ? 'ar-EG-u-nu-latn' : 'en-GB', opts);
}

/** Run ``fn`` every ``ms`` while the page is visible, and when it becomes visible again. */
export function usePoll(fn: () => void, ms: number, deps: unknown[] = []) {
  const ref = useRef(fn);
  ref.current = fn;
  useEffect(() => {
    const tick = () => document.visibilityState === 'visible' && ref.current();
    const id = setInterval(tick, ms);
    document.addEventListener('visibilitychange', tick);
    return () => {
      clearInterval(id);
      document.removeEventListener('visibilitychange', tick);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ms, ...deps]);
}
