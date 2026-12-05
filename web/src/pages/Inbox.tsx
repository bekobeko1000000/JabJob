import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bell, Calendar, Check, CheckCheck, Clock, CreditCard, Flag, Info, Mail, Megaphone, MessageCircle, PartyPopper,
  Star, User, Users, Video, BadgeCheck,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { api, type InboxItem } from '../api';
import { useAuth } from '../auth';
import { useI18n } from '../i18n';
import { ago, EmptyState, PageSkeleton } from '../components/ui';

const ICONS: Record<string, LucideIcon> = {
  star: Star, video: Video, calendar: Calendar, party: PartyPopper, info: Info, card: CreditCard, flag: Flag,
  user: User, chat: MessageCircle, clock: Clock, bell: Bell, mail: Mail, users: Users, megaphone: Megaphone,
  check: BadgeCheck,
};
const TONE: Record<string, string> = {
  star: 'brand', party: 'good', calendar: 'violet', video: 'info', chat: 'info', user: 'brand', check: 'good',
  flag: 'warn', clock: 'warn',
};

export default function Inbox() {
  const { setUnread } = useAuth();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [items, setItems] = useState<InboxItem[] | null>(null);
  const [more, setMore] = useState(true);

  const load = async (before?: number) => {
    const out = await api<{ items: InboxItem[]; unread: number }>(`/inbox?limit=40${before ? `&before=${before}` : ''}`);
    setItems((xs) => (before && xs ? [...xs, ...out.items] : out.items));
    setMore(out.items.length === 40);
    setUnread(out.unread);
  };
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const open = async (n: InboxItem) => {
    if (!n.read) {
      const out = await api<{ unread: number }>('/inbox/read', { ids: [n.id] }).catch(() => null);
      if (out) setUnread(out.unread);
      setItems((xs) => xs && xs.map((x) => (x.id === n.id ? { ...x, read: true } : x)));
    }
    if (n.link) nav(n.link);
  };
  const readAll = async () => {
    const out = await api<{ unread: number }>('/inbox/read', { all: true });
    setUnread(out.unread);
    setItems((xs) => xs && xs.map((x) => ({ ...x, read: true })));
  };

  if (!items) return <PageSkeleton />;
  const today = new Date().toDateString();
  const groups: [string, InboxItem[]][] = [
    [t('today'), items.filter((n) => new Date(n.date.replace(' ', 'T') + 'Z').toDateString() === today)],
    [t('earlier'), items.filter((n) => new Date(n.date.replace(' ', 'T') + 'Z').toDateString() !== today)],
  ];
  return (
    <div className="page narrow-page inbox">
      <div className="page-head">
        <h1 className="page-title">{t('notifications')}</h1>
        {items.some((n) => !n.read) && (
          <button className="btn ghost small-btn" onClick={readAll}><CheckCheck size={16} /> {t('mark_all_read')}</button>
        )}
      </div>
      {items.length === 0 && (
        <EmptyState icon={<Bell size={34} />} title={t('inbox_empty')} text={t('inbox_empty_text')} />
      )}
      {groups.map(([title, list]) =>
        list.length ? (
          <section key={title}>
            <h4 className="section-label">{title}</h4>
            <div className="list-card">
              {list.map((n) => {
                const Icon = ICONS[n.icon] || Bell;
                return (
                  <button key={n.id} className={'list-row inbox-row' + (n.read ? '' : ' unread')} onClick={() => open(n)}>
                    <span className={'row-icon ' + (TONE[n.icon] || '')}><Icon size={19} /></span>
                    <span className="row-main">
                      <span className="row-title">{n.title}</span>
                      <span className="row-sub">{n.body}</span>
                    </span>
                    <span className="row-meta">
                      {ago(n.date, lang)}
                      {!n.read && <span className="unread-dot" />}
                      {n.read && <Check size={14} className="muted" />}
                    </span>
                  </button>
                );
              })}
            </div>
          </section>
        ) : null,
      )}
      {more && items.length > 0 && (
        <button className="btn block" onClick={() => load(items[items.length - 1].id)}>{t('load_more')}</button>
      )}
    </div>
  );
}
