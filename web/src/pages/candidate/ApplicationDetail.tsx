import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  BadgeCheck, CalendarCheck, CalendarClock, CalendarPlus, Check, CircleX, Eye, Gift, LogOut, MessageCircle, PartyPopper, Send, Star, Video,
} from 'lucide-react';
import { api, canAnswer, serverUrl, type Application } from '../../api';
import { label, useI18n, type Key } from '../../i18n';
import { Avatar, localTime, PageSkeleton, useToast } from '../../components/ui';
import RateEmployer from '../../components/RateEmployer';
import HiredCard from '../../components/HiredCard';
import { SlotPicker } from './Applications';

const ICON: Record<string, typeof Send> = {
  applied: Send, viewed: Eye, shortlisted: Star, questions: Video, answers: Check, interview: CalendarCheck,
  hired: PartyPopper, not_selected: CircleX, withdrawn: LogOut, offer: Gift, offer_declined: CircleX,
};

/** One application: where it stands (timeline) and what to do next. */
export default function ApplicationDetail() {
  const { id } = useParams();
  const { t, lang } = useI18n();
  const [a, setA] = useState<Application | null>(null);
  const [confirmW, setConfirmW] = useState(false);
  const [note, setNote] = useState('');
  const [askTime, setAskTime] = useState(false);
  const [declining, setDeclining] = useState(false);
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<any>, msg: string) => {
    setBusy(true);
    try { await fn(); toast(msg); setNote(''); setAskTime(false); setDeclining(false); load(); } catch (e: any) { toast(e.message, 'bad'); } finally { setBusy(false); }
  };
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
      {a.status === 'hired' && <HiredCard appId={a.id} />}
      {a.status === 'not_selected' && (
        <div className="card soft-card">
          <strong>{t('not_this_time')}</strong>
          {a.not_selected_reason && <p className="small">{t(('cand_why_' + a.not_selected_reason) as Key) || ''}</p>}
          <p className="small muted">{t('not_this_time_tip')}</p>
          <Link className="btn small-btn soft" to="/jobs">{t('find_jobs')}</Link>
        </div>
      )}

      {a.status === 'offer' && a.offer && (
        <div className="card offer-card">
          <div className="offer-head"><Gift size={22} /> <strong>{t('offer_title')}</strong></div>
          <div className="offer-pay">{a.offer.pay ? `${a.offer.pay.toLocaleString()} ${a.offer.currency || ''}` : t('pay_tbd')}
            {a.offer.pay ? <span className="muted small"> {label(a.offer.pay_period)}</span> : null}</div>
          <div className="small">{t('offer_start')}: <b>{a.offer.start_date ? localTime(a.offer.start_date + ' 00:00:00', lang, { weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' }) : t('start_tbd')}</b></div>
          {a.offer.place && <div className="small">{t('offer_place')}: <b>{a.offer.place}</b></div>}
          {a.offer.note && <p className="small offer-note">{a.offer.note}</p>}
          {declining ? (
            <>
              <textarea rows={2} placeholder={t('offer_decline_note')} value={note} onChange={(e) => setNote(e.target.value)} />
              <div className="row">
                <button className="btn ghost" onClick={() => setDeclining(false)}>{t('cancel')}</button>
                <button className="btn danger" disabled={busy} onClick={() => run(() => api(`/candidate/applications/${a.id}/offer`, { accept: false, note }), t('offer_declined_done'))}>{t('offer_decline')}</button>
              </div>
            </>
          ) : (
            <div className="row">
              <button className="btn primary grow" disabled={busy} onClick={() => run(() => api(`/candidate/applications/${a.id}/offer`, { accept: true }), t('offer_accepted_done'))}><Check size={16} /> {t('offer_accept')}</button>
              <button className="btn ghost" onClick={() => setDeclining(true)}>{t('offer_decline')}</button>
            </div>
          )}
        </div>
      )}
      {a.questions_expired && (
        <div className="card soft-card">
          <strong>{t('time_over')}</strong>
          <p className="small">{t('cand_time_over')}</p>
        </div>
      )}
      {canAnswer(a) && (
        <Link className="btn primary block" to={`/me/applications/${a.id}/answer`}>
          <Video size={18} /> {t('answer_questions')} ({a.questions.filter((q) => q.answer).length}/{a.questions.length})
        </Link>
      )}
      {a.status === 'round2' && (
        <div className="card">
          <SlotPicker app={a} onBooked={load} />
          {a.booked_slot && (
            <div className="row wrap gap-s">
              {a.booked_slot.meeting_url && (/\/i\/[\w-]+$/.test(a.booked_slot.meeting_url) ? (
                // JabJob's own interview room opens inside the app
                <Link className="btn small-btn primary" to={a.booked_slot.meeting_url.slice(a.booked_slot.meeting_url.lastIndexOf('/i/'))}><Video size={15} /> {t('join_call')}</Link>
              ) : (
                <a className="btn small-btn primary" href={a.booked_slot.meeting_url} target="_blank" rel="noreferrer"><Video size={15} /> {t('join_call')}</a>
              ))}
              <a className="btn small-btn" href={serverUrl(`/api/jabjob/slots/${a.booked_slot.id}/ics`)}>
                <CalendarPlus size={15} /> {t('add_to_calendar')}
              </a>
              <button className="btn small-btn ghost" onClick={() => setAskTime(!askTime)}><CalendarClock size={15} /> {t('ask_another_time')}</button>
            </div>
          )}
          {a.booked_slot && askTime && (
            <div className="ask-time">
              <p className="small muted">{t('ask_another_time_help')}</p>
              <textarea rows={2} placeholder={t('ask_another_time_note')} value={note} onChange={(e) => setNote(e.target.value)} />
              <button className="btn soft" disabled={busy} onClick={() => run(() => api(`/candidate/applications/${a.id}/reschedule`, { note }), t('ask_another_time_done'))}>{t('ask_another_time_send')}</button>
            </div>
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
