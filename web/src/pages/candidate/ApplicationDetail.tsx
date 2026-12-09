import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  BadgeCheck, CalendarCheck, CalendarPlus, Check, CircleX, Eye, LogOut, MessageCircle, PartyPopper, Send, Star, Video,
} from 'lucide-react';
import { api, serverUrl, type Application } from '../../api';
import { useI18n, type Key } from '../../i18n';
import { Avatar, localTime, PageSkeleton, useToast } from '../../components/ui';
import RateEmployer from '../../components/RateEmployer';
import { SlotPicker } from './Applications';

const ICON: Record<string, typeof Send> = {
  applied: Send, viewed: Eye, shortlisted: Star, questions: Video, answers: Check, interview: CalendarCheck,
  hired: PartyPopper, not_selected: CircleX, withdrawn: LogOut,
};

/** One application: where it stands (timeline) and what to do next. */
export default function ApplicationDetail() {
  const { id } = useParams();
  const { t, lang } = useI18n();
  const [a, setA] = useState<Application | null>(null);
  const [confirmW, setConfirmW] = useState(false);
  const toast = useToast();
  const load = () => api<{ application: Application }>(`/candidate/applications/${id}`).then((o) => setA(o.application));
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);
  if (!a) return <PageSkeleton cards={2} />;
  return (
    <div className="page narrow-page">
      <div className="detail-head">
        <Avatar name={a.job.employer} src={serverUrl(a.employer_photo || null)} size={60} />
        <div>
          <h1 className="page-title">{a.job.title}</h1>
          <div className="muted">
            {a.job.employer} {a.employer_verified && <BadgeCheck size={15} className="verified" />}
            {a.job.area ? ` · ${a.job.area}` : ''}
          </div>
        </div>
      </div>
      <div className="row">
        <span className={`status s-${a.status}`}>{t(`status_${a.status}` as any)}</span>
        {a.viewed && a.status !== 'withdrawn' && <span className="tag info"><Eye size={13} /> {t('seen_by_employer')} · {localTime(a.viewed, lang, { day: 'numeric', month: 'short' })}</span>}
        {a.job_token && <Link className="link small" to={`/j/${a.job_token}`}>{t('view_job')}</Link>}
      </div>
      {a.status === 'not_selected' && (
        <div className="card soft-card">
          <strong>{t('not_this_time')}</strong>
          {a.not_selected_reason && <p className="small">{t(('cand_why_' + a.not_selected_reason) as Key) || ''}</p>}
          <p className="small muted">{t('not_this_time_tip')}</p>
          <Link className="btn small-btn soft" to="/jobs">{t('find_jobs')}</Link>
        </div>
      )}

      {a.status === 'answer_questions' && (
        <Link className="btn primary block" to={`/me/applications/${a.id}/answer`}>
          <Video size={18} /> {t('answer_questions')} ({a.questions.filter((q) => q.answer).length}/{a.questions.length})
        </Link>
      )}
      {a.status === 'round2' && (
        <div className="card">
          <SlotPicker app={a} onBooked={load} />
          {a.booked_slot && (
            <a className="btn small-btn" href={serverUrl(`/api/jabjob/slots/${a.booked_slot.id}/ics`)}>
              <CalendarPlus size={15} /> {t('add_to_calendar')}
            </a>
          )}
        </div>
      )}
      {a.can_review && <RateEmployer app={a} onDone={load} />}
      {a.can_chat && (
        <Link className="btn block soft" to={`/messages/${a.id}`}><MessageCircle size={18} /> {t('message_employer')}</Link>
      )}

      <h4 className="section-label">{t('progress')}</h4>
      <ol className="timeline">
        {(a.timeline || []).map((s) => {
          const Icon = ICON[s.key] || Check;
          return (
            <li key={s.key} className={'tl-' + s.state}>
              <span className="tl-dot"><Icon size={15} /></span>
              <div className="tl-body">
                <strong>{t(('tl_' + s.key) as Key)}</strong>
                <span className="muted small">
                  {s.date ? localTime(s.date, lang) : s.state === 'current' ? t('tl_waiting') : ''}
                </span>
                {s.state === 'current' && s.hint && <span className="small tl-hint">{t(('tl_hint_' + s.hint) as Key)}</span>}
              </div>
            </li>
          );
        })}
      </ol>
      {a.can_withdraw && (confirmW ? (
        <div className="card warn-card">
          <p className="small">{t('withdraw_q')}</p>
          <div className="row">
            <button className="btn ghost" onClick={() => setConfirmW(false)}>{t('cancel')}</button>
            <button className="btn danger" onClick={async () => {
              try { await api(`/candidate/applications/${a.id}/withdraw`, {}); toast(t('withdrawn_done')); setConfirmW(false); load(); } catch (e: any) { toast(e.message, 'bad'); }
            }}>{t('withdraw')}</button>
          </div>
        </div>
      ) : (
        <button className="link danger small" onClick={() => setConfirmW(true)}><LogOut size={14} /> {t('withdraw_application')}</button>
      ))}
    </div>
  );
}
