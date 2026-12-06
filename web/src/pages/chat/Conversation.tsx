import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, BadgeCheck, Ban, Lock, MoreVertical, SendHorizontal } from 'lucide-react';
import ReportButton from '../../components/ReportButton';
import { api, ApiError, serverUrl } from '../../api';
import { useAuth } from '../../auth';
import { useI18n, type Key } from '../../i18n';
import { haptic } from '../../theme';
import { Avatar, localTime, PageSkeleton, usePoll, useToast } from '../../components/ui';
import type { ThreadHead } from './Chats';

interface Msg { id: number; side: 'employer' | 'candidate'; author: string; body: string; date: string; read: boolean; pending?: boolean }

const QUICK: Record<'employer' | 'candidate', Key[]> = {
  employer: ['qr_e1', 'qr_e2', 'qr_e3', 'qr_e4'],
  candidate: ['qr_c1', 'qr_c2', 'qr_c3'],
};

export default function Conversation() {
  const { id } = useParams();
  const { me, refresh } = useAuth();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const toast = useToast();
  const [head, setHead] = useState<(ThreadHead & { side: 'employer' | 'candidate' }) | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const [menu, setMenu] = useState<'' | 'menu' | 'report'>('');
  const end = useRef<HTMLDivElement>(null);
  const lastId = msgs.filter((m) => !m.pending).slice(-1)[0]?.id;

  const load = async (after?: number) => {
    try {
      const out = await api<ThreadHead & { side: 'employer' | 'candidate'; messages: Msg[] }>(
        `/chats/${id}${after ? `?after=${after}` : ''}`);
      setHead(out);
      if (out.messages.length || !after) setMsgs((xs) => (after ? [...xs.filter((m) => !m.pending), ...out.messages] : out.messages));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    }
  };
  useEffect(() => {
    load().then(() => refresh());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);
  usePoll(() => load(lastId), 5000, [lastId]);
  useLayoutEffect(() => {
    end.current?.scrollIntoView({ block: 'end' });
  }, [msgs.length]);

  const send = async (body: string) => {
    body = body.trim();
    if (!body || !head) return;
    const temp: Msg = { id: -Date.now(), side: head.side, author: me?.name || '', body, date: new Date().toISOString(), read: false, pending: true };
    setMsgs((xs) => [...xs, temp]);
    setText('');
    haptic(8);
    try {
      const out = await api<{ message: Msg }>(`/chats/${id}`, { body });
      setMsgs((xs) => xs.map((m) => (m.id === temp.id ? out.message : m)));
    } catch (e) {
      setMsgs((xs) => xs.filter((m) => m.id !== temp.id));
      setText(body);
      toast(e instanceof ApiError ? e.message : String(e), 'bad');
    }
  };

  const setBlocked = async (block: boolean) => {
    setMenu('');
    try {
      const out = await api<ThreadHead & { side: 'employer' | 'candidate' }>(`/chats/${id}/block`, { block });
      setHead((h) => (h ? { ...h, ...out } : h));
      toast(t(block ? 'chat_blocked_done' : 'chat_unblocked_done'));
    } catch (e) {
      toast(e instanceof ApiError ? e.message : String(e), 'bad');
    }
  };

  if (error) return <div className="page narrow-page"><p className="error">{error}</p></div>;
  if (!head) return <PageSkeleton cards={2} />;
  const days: { day: string; items: Msg[] }[] = [];
  for (const m of msgs) {
    const day = localTime(m.date, lang, { weekday: 'long', day: 'numeric', month: 'long' });
    if (!days.length || days[days.length - 1].day !== day) days.push({ day, items: [] });
    days[days.length - 1].items.push(m);
  }
  const back = head.side === 'employer' ? '/messages' : '/messages';
  return (
    <div className="conversation">
      <div className="chat-head">
        <button className="icon-btn" onClick={() => (history.length > 1 ? nav(-1) : nav(back))} aria-label={t('back')}>
          <ArrowLeft size={22} className="flip-rtl" />
        </button>
        <Avatar name={head.other.name} src={serverUrl(head.other.photo)} size={40} />
        <div className="chat-head-main">
          <strong>{head.other.name} {head.other.verified && <BadgeCheck size={15} className="verified" />}</strong>
          <Link className="muted small" to={head.side === 'employer' ? `/employer/jobs/${head.job.id}/shortlist` : `/me/applications/${head.applicant_id}`}>
            {head.job.title}
          </Link>
        </div>
        <button className="icon-btn" onClick={() => setMenu(menu ? '' : 'menu')} aria-label={t('more')} aria-expanded={!!menu}>
          <MoreVertical size={22} />
        </button>
      </div>
      {menu === 'menu' && (
        <div className="chat-menu card">
          {head.blocked_by_me ? (
            <button className="btn ghost block" onClick={() => setBlocked(false)}>{t('chat_unblock')}</button>
          ) : !head.blocked && (
            <button className="btn ghost block" onClick={() => setBlocked(true)}><Ban size={16} /> {t('chat_block')}</button>
          )}
          <button className="btn ghost block" onClick={() => setMenu('report')}>{t('chat_report')}</button>
          <p className="muted small">{t('chat_block_info')}</p>
        </div>
      )}
      {menu === 'report' && (
        <div className="chat-menu card">
          <ReportButton chatId={head.applicant_id} startOpen
            onDone={(out) => { setHead((h) => (h ? { ...h, ...(out as Partial<ThreadHead>) } : h)); setTimeout(() => setMenu(''), 1800); }} />
        </div>
      )}
      <div className="chat-body">
        {msgs.length === 0 && <p className="chat-hint">{t(head.side === 'employer' ? 'chat_start_employer' : 'chat_start_candidate')}</p>}
        {days.map((d) => (
          <div key={d.day}>
            <div className="day-sep"><span>{d.day}</span></div>
            {d.items.map((m) => (
              <div key={m.id} className={'bubble ' + (m.side === head.side ? 'mine' : 'theirs') + (m.pending ? ' pending' : '')}>
                {m.side !== head.side && head.side === 'candidate' && <span className="bubble-author">{m.author}</span>}
                <span className="bubble-text">{m.body}</span>
                <span className="bubble-time">
                  {localTime(m.date, lang, { hour: '2-digit', minute: '2-digit' })}
                  {m.side === head.side && <span className="ticks">{m.pending ? '•' : m.read ? '✓✓' : '✓'}</span>}
                </span>
              </div>
            ))}
          </div>
        ))}
        <div ref={end} />
      </div>
      {head.can_send ? (
        <div className="chat-compose">
          {msgs.length < 2 && (
            <div className="quick-replies">
              {QUICK[head.side].map((k) => <button key={k} className="chip" onClick={() => send(t(k))}>{t(k)}</button>)}
            </div>
          )}
          <form className="compose-row" onSubmit={(e) => (e.preventDefault(), send(text))}>
            <textarea
              rows={1}
              value={text}
              placeholder={t('type_message')}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && !('ontouchstart' in window)) {
                  e.preventDefault();
                  send(text);
                }
              }}
              maxLength={2000}
            />
            <button className="send-btn" disabled={!text.trim()} aria-label={t('send')}>
              <SendHorizontal size={20} className="flip-rtl" />
            </button>
          </form>
        </div>
      ) : (
        <div className="chat-closed"><Lock size={16} /> {t(head.blocked ? (head.blocked_by_me ? 'chat_you_blocked' : 'chat_closed') : 'chat_closed')}</div>
      )}
    </div>
  );
}
