import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BadgeCheck, CalendarCheck, ChevronRight, ClipboardList, MessageCircle, Video, Eye } from 'lucide-react';
import { api, canAnswer, serverUrl, type Application } from '../../api';
import { label, useI18n, tr } from '../../i18n';
import { Avatar, EmptyState, localTime, PageSkeleton, useToast } from '../../components/ui';

const ORDER = ['sent', 'shortlisted', 'answer_questions', 'answers_sent', 'round2', 'offer', 'hired'];

export function SlotPicker({ app, onBooked }: { app: Application; onBooked: () => void }) {
  const { t, lang } = useI18n();
  const toast = useToast();
  const book = async (slotId: number) => {
    try {
      await api(`/candidate/applications/${app.id}/book`, { slot_id: slotId });
      toast(t('booked'));
      onBooked();
    } catch (e: any) {
      toast(e.message, 'bad');
    }
  };
  return (
    <div className="action">
      {app.booked_slot ? (
        <p className="success booked-line"><CalendarCheck size={16} /> {t('booked')}: {localTime(app.booked_slot.start, lang)} · {label(app.booked_slot.mode)}{' '}
          {app.booked_slot.meeting_url
            ? (/\/i\/[\w-]+$/.test(app.booked_slot.meeting_url)
              ? <Link to={app.booked_slot.meeting_url.slice(app.booked_slot.meeting_url.lastIndexOf('/i/'))} className="link">{t('join_call')}</Link>
              : <a href={app.booked_slot.meeting_url} target="_blank" rel="noreferrer" className="link">{t('join_call')}</a>)
            : app.booked_slot.location || ''}</p>
      ) : (
        <>
          <div className="small"><b>{t('pick_slot')}</b></div>
          {app.slots.length === 0 && <p className="muted small">{tr('times_soon')}</p>}
        </>
      )}
      <div className="slots">
        {app.slots.filter((s) => !app.booked_slot || s.id !== app.booked_slot.id).map((s) => (
          <button key={s.id} className="btn ghost slot-btn" onClick={() => book(s.id)}>
            {localTime(s.start, lang)} · {label(s.mode)}
          </button>
        ))}
      </div>
    </div>
  );
}

export default function Applications() {
  const { t } = useI18n();
  const [apps, setApps] = useState<Application[] | null>(null);
  const [tab, setTab] = useState<'active' | 'closed'>('active');
  const load = () => api<{ applications: Application[] }>('/candidate/applications').then((o) => setApps(o.applications));
  useEffect(() => {
    load();
  }, []);
  if (!apps) return <PageSkeleton />;
  const closed = (a: Application) => ['not_selected', 'withdrawn', 'offer_declined'].includes(a.status);
  const shown = apps.filter((a) => (tab === 'closed') === closed(a));
  return (
    <div className="page narrow-page">
      <h1 className="page-title">{t('my_applications')}</h1>
      <div className="segmented">
        <button className={tab === 'active' ? 'on' : ''} onClick={() => setTab('active')}>{t('active')} · {apps.filter((a) => !closed(a)).length}</button>
        <button className={tab === 'closed' ? 'on' : ''} onClick={() => setTab('closed')}>{t('closed')} · {apps.filter(closed).length}</button>
      </div>
      {shown.length === 0 && (
        <EmptyState icon={<ClipboardList size={34} />} title={t('no_applications')} text={t('no_applications_text')}
          action={<Link className="btn primary" to="/jobs">{t('browse_jobs')}</Link>} />
      )}
      {shown.map((a) => {
        const step = Math.max(0, ORDER.indexOf(a.status));
        return (
          <div className="card app-card" key={a.id}>
            <Link to={`/me/applications/${a.id}`} className="app-card-head">
              <Avatar name={a.job.employer} src={serverUrl(a.employer_photo || null)} size={44} />
              <div className="row-main">
                <strong>{a.job.title}</strong>
                <span className="muted small">
                  {a.job.employer} {a.employer_verified && <BadgeCheck size={13} className="verified" />}
                  {a.job.area ? ` · ${a.job.area}` : ''}
                </span>
                {a.viewed && !closed(a) && <span className="small seen"><Eye size={12} /> {t('seen_by_employer')}</span>}
              </div>
              <span className={`status s-${a.status}`}>{t(`status_${a.status}` as any)}</span>
              <ChevronRight size={18} className="chev" />
            </Link>
            {!closed(a) && (
              <div className="progress-steps" aria-hidden>
                {ORDER.map((s, i) => <span key={s} className={i <= step ? 'on' : ''} />)}
              </div>
            )}
            {a.questions_expired && <p className="small muted">{t('cand_time_over')}</p>}
            {a.status === 'offer' && <Link className="btn primary block" to={`/me/applications/${a.id}`}>{t('todo_offer')}</Link>}
            {canAnswer(a) && (
              <div className="action">
                {a.screening_open && <div className="small">{t('screen_unfinished')}</div>}
                {a.questions_deadline && <div className="muted small">{t('deadline')}: {localTime(a.questions_deadline, document.documentElement.lang)}</div>}
                <Link className="btn primary" to={`/me/applications/${a.id}/answer`}>
                  <Video size={17} /> {t('answer_questions')} ({a.questions.filter((q) => q.answer).length}/{a.questions.length})
                </Link>
              </div>
            )}
            {a.status === 'round2' && <SlotPicker app={a} onBooked={load} />}
            {a.can_chat && (
              <Link className="btn small-btn soft chat-btn" to={`/messages/${a.id}`}><MessageCircle size={15} /> {t('message_employer')}</Link>
            )}
          </div>
        );
      })}
    </div>
  );
}
