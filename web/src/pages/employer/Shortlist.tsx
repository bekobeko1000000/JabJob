import ErrorNote from '../../components/ErrorNote';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, serverUrl, type CandidateStatus, type EmployerApplicant, type Job, type Label as JLabel } from '../../api';
import HintBox from '../../components/HintBox';
import VideoPlayer from '../../components/VideoPlayer';
import { useVideoThumb } from '../../components/VideoThumb';
import { label, useI18n, tr, type Key } from '../../i18n';
import { EmptyState, PageSkeleton } from '../../components/ui';
import { useAuth } from '../../auth';
import { activeCount, CandidateFilterFields, Sheet, toParams, type FilterValues } from '../../components/Filters';
import { LabelPicker, OfferSheet, ReasonSheet, ScorecardPanel, ScorePill } from '../../components/ApplicantTools';
import { CalendarDays, Clock, Download, Layers, MessageCircle, PartyPopper, Phone, SlidersHorizontal, UploadCloud, Users, Video } from 'lucide-react';

const TABS: { key: string; statuses: CandidateStatus[]; title: Key }[] = [
  { key: 'short', statuses: ['shortlisted'], title: 'tab_short' },
  { key: 'asked', statuses: ['answer_questions'], title: 'tab_asked' },
  { key: 'answered', statuses: ['answers_sent'], title: 'tab_answered' },
  { key: 'round2', statuses: ['round2'], title: 'tab_round2' },
  { key: 'offer', statuses: ['offer', 'offer_declined'], title: 'tab_offer' },
  { key: 'hired', statuses: ['hired'], title: 'tab_hired' },
];
const fmt = (s: string) => new Date(s.replace(' ', 'T') + 'Z').toLocaleString(document.documentElement.lang === 'ar' ? 'ar-EG-u-nu-latn' : [], { dateStyle: 'medium', timeStyle: 'short' });

// Screens E5 (shortlist, send questions), E6 (compare answers, rate),
// E7 (round 2 invite) and E8 (decide).
export default function Shortlist() {
  const { id } = useParams();
  const { t } = useI18n();
  const [qHours, setQHours] = useState(72);
  const [job, setJob] = useState<Job | null>(null);
  const [apps, setApps] = useState<EmployerApplicant[]>([]);
  const [tab, setTab] = useState(() => {
    const wanted = new URLSearchParams(window.location.search).get('tab');
    return TABS.some((x) => x.key === wanted) ? wanted! : 'short';
  });
  const [selected, setSelected] = useState<number[]>([]);
  const [rate, setRate] = useState(1.5);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [noSlots, setNoSlots] = useState(false);
  const tabsRef = useRef<HTMLDivElement>(null);
  const ready = !!job;
  useEffect(() => { tabsRef.current?.querySelector('.on')?.scrollIntoView({ block: 'nearest', inline: 'center' }); }, [tab, ready]);
  const noSlotsRef = useRef<HTMLDivElement>(null);
  useEffect(() => { if (noSlots) noSlotsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' }); }, [noSlots]);
  const { catalog } = useAuth();
  const navigate = useNavigate();
  const openInterview = async (a: EmployerApplicant) => {
    if (a.interview) return navigate(`/employer/interviews/${a.interview.id}`);
    try {
      const out = await api<{ interview: { id: number } }>(`/employer/applicants/${a.id}/interview`, {});
      navigate(`/employer/interviews/${out.interview.id}`);
    } catch (e: any) {
      setError(e.message);
    }
  };
  const [f, setF] = useState<FilterValues>({});
  const [sheet, setSheet] = useState(false);
  const [labels, setLabels] = useState<JLabel[]>([]);
  const [rejecting, setRejecting] = useState<EmployerApplicant | null>(null);
  const [offering, setOffering] = useState<EmployerApplicant | null>(null);
  const fKey = JSON.stringify(f);

  const load = () => {
    api<{ job: Job }>(`/employer/jobs/${id}`).then((o) => setJob(o.job));
    const params = toParams(f);
    if (f.lang) { params.set('lang_code', f.lang); params.delete('lang'); }
    api<{ applicants: EmployerApplicant[] }>(`/employer/jobs/${id}/applicants?` + params.toString()).then((o) => setApps(o.applicants));
  };
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, fKey]);
  useEffect(() => { api<{ labels: JLabel[] }>('/employer/labels').then((o) => setLabels(o.labels)).catch(() => undefined); }, []);
  const update = (a: EmployerApplicant) => setApps((as) => as.map((x) => (x.id === a.id ? { ...x, ...a } : x)));
  const current = TABS.find((x) => x.key === tab)!;
  const list = useMemo(() => apps.filter((a) => current.statuses.includes(a.status)), [apps, current]);
  const count = (statuses: CandidateStatus[]) => apps.filter((a) => statuses.includes(a.status)).length;

  const act = async (fn: () => Promise<any>, msg: string) => {
    setError('');
    setInfo('');
    setNoSlots(false);
    try {
      await fn();
      setSelected([]);
      setInfo(msg);
      load();
    } catch (e: any) {
      if (e.code === 'no_slots') setNoSlots(true);
      else setError(e.message);
    }
  };
  const late = list.filter((a) => a.questions_expired);
  const moreTime = (who: number[]) =>
    act(() => api(`/employer/jobs/${id}/questions/send`, { applicant_ids: who, hours: 24 }), tr('msg_more_time'));
  const hire = (a: EmployerApplicant) => {
    const name = a.candidate?.name || '';
    if (confirm(t('hire_q').replace('{name}', name)))
      act(() => api(`/employer/applicants/${a.id}/decide`, { hired: true }), tr('msg_hired').replace('{name}', name));
  };
  const freeSlots = (job?.slots || []).filter((s) => !s.booked && new Date(s.start.replace(' ', 'T') + 'Z') > new Date()).length;
  const noTime = apps.filter((a) => a.status === 'round2' && !a.slot).length;
  const ids = selected.length ? selected : list.map((a) => a.id);
  const toggle = (aid: number) => setSelected((s) => (s.includes(aid) ? s.filter((x) => x !== aid) : [...s, aid]));
  const saveRating = (a: EmployerApplicant, rating?: number, notes?: string) =>
    api(`/employer/applicants/${a.id}/rate`, { rating, notes }).then((o: any) =>
      setApps((as) => as.map((x) => (x.id === a.id ? { ...x, ...o.applicant } : x))),
    );

  if (!job) return <PageSkeleton />;
  return (
    <div className="page">
      <div className="screen-head">
        <div>
          <h1 className="page-title">{t('shortlist')}</h1>
          <div className="screen-sub">{job.title}</div>
        </div>
        <div className="screen-actions">
          <button className={'btn icon-only' + (activeCount(f) ? ' primary' : '')} onClick={() => setSheet(true)} aria-label={t('filters')} title={t('filters')}><SlidersHorizontal size={18} /></button>
          <a className="btn icon-only" href={serverUrl(`/api/jabjob/employer/jobs/${job.id}/export?scope=shortlist`)} target="_blank" rel="noreferrer" aria-label={t('export_excel')} title={t('export_excel')}><Download size={18} /></a>
          <Link className="btn icon-only" to={`/employer/jobs/${job.id}/deck`} aria-label={t('review')} title={t('review')}><Layers size={18} /></Link>
        </div>
      </div>
      {catalog && (
        <Sheet open={sheet} title={t('filters')} count={list.length} onClose={() => setSheet(false)} onReset={() => setF({})}>
          <CandidateFilterFields f={f} set={(k, v) => setF((x) => ({ ...x, [k]: v }))} catalog={catalog} labels={labels} applicants />
        </Sheet>
      )}
      <OfferSheet app={offering} open={!!offering} onClose={() => setOffering(null)}
        defaults={{ pay: job.pay?.max || job.pay?.min || null, period: (job.pay?.period as string) || 'month', place: job.area?.name || null }}
        onSent={(a) => { setOffering(null); update(a); setInfo(tr('msg_offer_sent').replace('{name}', a.candidate?.name || '')); setTab('offer'); }} />
      <ReasonSheet open={!!rejecting} name={rejecting?.candidate?.name || ''} onClose={() => setRejecting(null)}
        onPick={(reason) => { const a = rejecting!; setRejecting(null); act(() => api(`/employer/applicants/${a.id}/decide`, { hired: false, reason }), tr('msg_rejected').replace('{name}', a.candidate?.name || '')); }} />
      <div className="tabs" ref={tabsRef}>
        {TABS.map((x) => (
          <button key={x.key} className={'tab' + (tab === x.key ? ' on' : '')} onClick={() => { setTab(x.key); setSelected([]); }}>
            {tr(x.title)} <span className="count">{count(x.statuses)}</span>
          </button>
        ))}
      </div>

      {list.length > 0 && ['short', 'answered'].includes(tab) && (
        <div className="bulk">
          <div className="bulk-note">
            <span>{selected.length ? tr('n_selected').replace('{n}', String(selected.length)) : tr('applies_all')}</span>
            {tab === 'short' ? (
              <select className="deadline-select" value={qHours} onChange={(e) => setQHours(+e.target.value)} aria-label={t('answer_within')}>
                <option value={2}>{t('answer_2h')}</option>
                <option value={24}>{t('answer_24h')}</option>
                <option value={72}>{t('answer_72h')}</option>
              </select>
            ) : (
              <label>{t('play_speed')}
                <select value={rate} onChange={(e) => setRate(+e.target.value)}>
                  <option value={1}>1x</option><option value={1.25}>1.25x</option><option value={1.5}>1.5x</option><option value={2}>2x</option>
                </select>
              </label>
            )}
          </div>
          {tab === 'short' && (
            <button className="btn primary" onClick={() => act(() => api(`/employer/jobs/${job.id}/questions/send`, { applicant_ids: ids, hours: qHours }), tr('msg_q_sent'))}>
              <Video size={17} /> {t('send_questions')} ({ids.length})
            </button>
          )}
          <button className={'btn' + (tab === 'answered' ? ' primary' : '')} onClick={() => act(() => api(`/employer/jobs/${job.id}/round2`, { applicant_ids: ids }), tr('msg_round2'))}>
            <CalendarDays size={17} /> {t('invite_round2')} ({ids.length})
          </button>
        </div>
      )}
      {tab === 'asked' && (selected.length > 0 || late.length > 0) && (
        <div className="bulk">
          <button className="btn primary" onClick={() => moreTime(selected.length ? selected : late.map((a) => a.id))}>
            <Clock size={17} /> {t('give_more_time')} ({selected.length || late.length})
          </button>
        </div>
      )}
      {noSlots && (
        <div className="card iv-noslots" ref={noSlotsRef}>
          <b>{t('iv_noslots_title')}</b>
          <p className="small muted">{t('iv_noslots_body')}</p>
          <div className="row">
            <Link className="btn" to={`/employer/jobs/${job.id}#slots`}><CalendarDays size={15} className="ico" /> {t('iv_noslots_add')}</Link>
            {list.length === 1 && (
              <button className="btn iv-btn" onClick={() => openInterview(list[0])}><Video size={15} /> {t('iv_interview_now')}</button>
            )}
          </div>
        </div>
      )}
      {tab === 'round2' && noTime > freeSlots && (
        <div className="card warn-card">
          <strong>{t('more_slots_title')}</strong>
          <p className="small">{t('more_slots_text').replace('{n}', String(noTime)).replace('{free}', String(freeSlots))}</p>
          <Link className="btn small-btn" to={`/employer/jobs/${job.id}#slots`}><CalendarDays size={15} className="ico" /> {t('iv_noslots_add')}</Link>
        </div>
      )}
      {job.filled && !!job.waiting && (
        <div className="card warn-card">
          <strong>{tr('filled_title').replace('{n}', String(job.hired || 0))}</strong>
          <p className="small">{tr('filled_waiting').replace('{n}', String(job.waiting))}</p>
          <Link className="btn small-btn" to={`/employer/jobs/${job.id}`}>{t('filled_next')}</Link>
        </div>
      )}
      {info && <p className="success">{info}</p>}
      <ErrorNote error={error} />
      {tab === 'short' && !!job.questions?.length && (
        <details className="small"><summary>{tr('questions_to_send')}</summary><ol>{job.questions.map((q) => <li key={q.id}>{q.text}</li>)}</ol></details>
      )}
      {list.length === 0 && <EmptyState icon={<Users size={28} />} title={t('no_answer_yet')} />}

      <div className={tab === 'answered' ? 'compare' : 'grid'}>
        {list.map((a) => {
          const c = a.candidate!;
          return (
            <div key={a.id} className={'card applicant' + (selected.includes(a.id) ? ' selected' : '')}>
              <CandidateTop a={a} video={tab !== 'answered'} picked={selected.includes(a.id)} onPick={['short', 'asked', 'answered'].includes(tab) ? () => toggle(a.id) : undefined} />
              <div className="cand-actions">
                <button className={'btn iv-cta ' + (a.interview?.state === 'ended' ? 'soft' : '')} onClick={() => openInterview(a)}>
                  <Video size={17} /> {a.interview?.state === 'ended' ? t('iv_open_report') : a.interview ? t('iv_open_room') : t('iv_interview_now')}
                </button>
                <Link className="btn icon-only chat-btn" to={`/messages/${a.id}`} aria-label={t('message')} title={t('message')}><MessageCircle size={18} /></Link>
              </div>
              {tab === 'answered' && (
                <div className="answers">
                  {a.replies.map((r) => (
                    <div key={r.id} className="answer">
                      <div className="small"><b>{r.question}</b></div>
                      <VideoPlayer videoId={r.id} src={r.play_url} poster={r.thumb_url} vtt={r.captions_vtt} processing={r.processing} rate={rate} stamp={r.created} />
                      <HintBox video={r} compact />
                    </div>
                  ))}
                </div>
              )}
              <LabelPicker app={a} labels={labels} onLabels={setLabels} onUpdate={update} />
              {(tab === 'answered' || tab === 'round2' || tab === 'hired') && <ScorecardPanel app={a} onUpdate={update} />}
              {(tab === 'answered' || tab === 'round2') && (
                <>
                  <div className="stars">
                    {[1, 2, 3, 4, 5].map((n) => (
                      <button key={n} className={n <= (a.rating || 0) ? 'on' : ''} onClick={() => saveRating(a, n)}>★</button>
                    ))}
                  </div>
                  <textarea rows={2} placeholder={t('notes')} defaultValue={a.notes || ''} onBlur={(e) => saveRating(a, undefined, e.target.value)} />
                </>
              )}
              {tab === 'asked' && a.questions_deadline && (a.questions_expired ? (
                <div className="row between small">
                  <span className="error">{t('time_over')} · {fmt(a.questions_deadline)}</span>
                  <button className="btn small-btn" onClick={() => moreTime([a.id])}>{t('give_more_time')}</button>
                </div>
              ) : <div className="small muted">{t('answer_by')} {fmt(a.questions_deadline)}</div>)}
              {tab === 'round2' && (
                <div className="small">
                  {a.slot ? <><CalendarDays size={15} className="ico" /> {fmt(a.slot.start)} · {label(a.slot.mode)} {a.slot.meeting_url ? '' : a.slot.location || ''}</> : <span className="muted">{tr('waiting_pick_time')}</span>}
                  {a.slot?.meeting_url && !a.slot.interview_id && <div><a className="btn small-btn soft" href={a.slot.meeting_url} target="_blank" rel="noreferrer"><Video size={15} /> {t('join_call')}</a></div>}
                  {a.contact && <div><Phone size={15} className="ico" /> {a.contact.phone}</div>}
                </div>
              )}
              {tab === 'offer' && a.offer && (
                <div className={'offer-box small' + (a.status === 'offer_declined' ? ' declined' : '')}>
                  <div><PartyPopper size={15} className="ico" /> <b>{a.offer.pay ? `${a.offer.pay.toLocaleString()} ${a.offer.currency || ''} ${label(a.offer.pay_period)}` : t('pay_tbd')}</b>
                    {a.offer.start_date ? ` · ${t('offer_from')} ${a.offer.start_date}` : ''}</div>
                  {a.offer.place && <div className="muted">{a.offer.place}</div>}
                  <div className={a.status === 'offer_declined' ? 'error' : 'muted'}>
                    {a.status === 'offer_declined' ? t('offer_declined_by') : t('offer_waiting')}{a.offer.answer_note ? ` · “${a.offer.answer_note}”` : ''}
                  </div>
                  {a.contact && <div><Phone size={15} className="ico" /> {a.contact.phone}</div>}
                </div>
              )}
              {tab === 'offer' && a.status === 'offer' && (
                <div className="row">
                  <button className="btn soft" onClick={() => setOffering(a)}>{t('offer_edit')}</button>
                  <button className="btn primary" onClick={() => hire(a)}>✓ {t('mark_hired')}</button>
                </div>
              )}
              {(tab === 'round2' || tab === 'answered') && (
                <div className="row">
                  <button className="btn primary" onClick={() => setOffering(a)}><PartyPopper size={15} /> {t('make_offer')}</button>
                  <button className="btn soft" onClick={() => hire(a)}>✓ {t('hire')}</button>
                </div>
              )}
              {!['hired', 'offer_declined'].includes(a.status) && (
                <button className="btn ghost small-btn" onClick={() => setRejecting(a)}>{t('not_selected')}</button>
              )}
              {tab === 'hired' && a.contact && <div className="small"><Phone size={15} className="ico" /> {a.contact.phone}</div>}
              {tab === 'hired' && (
                <div className="small row wrap gap-s">
                  {a.odoo?.employee_ref ? <span className="success">✓ {t('in_odoo')}</span> : (
                    <>
                      {a.odoo?.error && <span className="error">{a.odoo.error}</span>}
                      <button className="btn tiny soft" onClick={() => act(() => api(`/employer/applicants/${a.id}/odoo-push`, {}), tr('msg_odoo_sent').replace('{name}', c.name))}>
                        <UploadCloud size={14} /> {t('add_to_odoo')}
                      </button>
                    </>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

/** Face, name, match and languages; the Vesume opens from its picture. */
function CandidateTop({ a, video, picked, onPick }: { a: EmployerApplicant; video: boolean; picked: boolean; onPick?: () => void }) {
  const c = a.candidate!;
  const { thumb, player } = useVideoThumb(c.vesume);
  return (
    <>
      <div className="cand-top">
        {video && thumb}
        <div className="cand-main">
          <div className="cand-name">
            <strong>{c.name}</strong>
            {onPick && <label className="check cand-pick"><input type="checkbox" checked={picked} onChange={onPick} aria-label={c.name} /></label>}
          </div>
          <span className="muted small">{[c.headline, c.area].filter(Boolean).join(' · ')}</span>
          <span className="small">{c.languages.map((l) => `${l.name} ${label(l.level)}`).join(' · ')}</span>
          <div className="cand-tags">
            {a.match_score > 0 && <span className="tag good">{tr('pct_match').replace('{n}', String(Math.round(a.match_score)))}</span>}
            <ScorePill app={a} />
            {(a.labels || []).map((l) => <span key={l.id} className={'chip label-chip on c' + (l.color % 6)}>{l.name}</span>)}
          </div>
        </div>
      </div>
      {video && player}
    </>
  );
}
