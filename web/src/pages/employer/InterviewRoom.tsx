import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  Bot, Check, CircleDot, ClipboardList, Copy, FileText, Lightbulb, Link2, Mic, MicOff, NotebookPen, PhoneOff, Plus,
  RefreshCw, Send, Share2, ShieldCheck, Sparkles, Star, Trash2, Users, Video, VideoOff, Wifi, WifiOff,
} from 'lucide-react';
import { api, serverUrl, uploadVideo, type EmployerApplicant, type UploadInstructions } from '../../api';
import { useI18n, type Key } from '../../i18n';
import { Avatar, PageSkeleton, localTime, useToast } from '../../components/ui';
import { ScorecardPanel } from '../../components/ApplicantTools';
import { Sheet } from '../../components/Filters';
import { blobToBase64, CallRecorder, InterviewCall, mmss, openCamera, SpeechChunker, type CallState } from '../../interviewCall';
import '../../interview.css';
import { copyText } from '../../text';

export interface IQuestion {
  id?: string; text: string; why?: string; area?: string; source?: 'ai' | 'own';
  asked?: boolean; asked_at?: number | null; note?: string; rating?: number | null; covered?: boolean;
}
export interface IRow { t: number; who: 'interviewer' | 'candidate'; text: string }
export interface ILive { notes?: string[]; follow_ups?: string[]; flags?: string[]; source?: string }
export interface IReport {
  summary?: string; highlights?: string[]; concerns?: string[];
  criteria?: { key: string; score: number; evidence: string }[];
  answers?: { question: string; answer: string }[]; next_steps?: string[]; source?: string;
}
interface Interview {
  id: number; state: 'scheduled' | 'live' | 'ended' | 'cancelled'; join_url: string;
  scheduled_at: string | null; started_at: string | null; ended_at: string | null; duration_seconds: number;
  guest_online: boolean; guest_agreed: boolean; host: string | null;
  questions: IQuestion[]; questions_source: string | null; transcript: IRow[]; live: ILive; notes: string;
  report: IReport; recording: { id: number; play_url: string | null; state: string } | null;
  report_url: string | null; shared_log: string; applicant: EmployerApplicant; job: { id: number; title: string };
  stt: boolean; ai: boolean; turn: boolean;
}

export default function InterviewRoom() {
  const { id } = useParams();
  const { t } = useI18n();
  const [itv, setItv] = useState<Interview | null>(null);
  const [error, setError] = useState('');
  const load = useCallback(() => api<{ interview: Interview }>(`/employer/interviews/${id}`).then((x) => setItv(x.interview)).catch((e) => setError(e.message)), [id]);
  useEffect(() => { load(); }, [load]);
  if (error) return <div className="page narrow-page"><p className="error">{error}</p></div>;
  if (!itv) return <PageSkeleton />;
  if (itv.state === 'live') return <LiveRoom itv={itv} setItv={setItv} />;
  if (itv.state === 'ended') return <AfterRoom itv={itv} setItv={setItv} />;
  if (itv.state === 'cancelled')
    return (
      <div className="page narrow-page">
        <p className="muted">{t('iv_cancelled')}</p>
        <Link className="btn" to={`/employer/jobs/${itv.job.id}/shortlist`}>← {itv.job.title}</Link>
      </div>
    );
  return <PrepRoom itv={itv} setItv={setItv} reload={load} />;
}

function CandidateHead({ itv }: { itv: Interview }) {
  const { t } = useI18n();
  const c = itv.applicant.candidate;
  return (
    <div className="iv-head">
      <Avatar name={c?.name || '?'} src={serverUrl(c?.vesume?.thumb_url || null)} size={48} />
      <div className="col" style={{ gap: 2, minWidth: 0 }}>
        <strong>{c?.name}</strong>
        <span className="muted small">{c?.headline || c?.roles?.join(', ')}</span>
        <Link className="small link" to={`/employer/jobs/${itv.job.id}/shortlist`}>{itv.job.title}</Link>
      </div>
      {itv.applicant.match_score ? <span className="match-pill">{itv.applicant.match_score}% {t('match')}</span> : null}
    </div>
  );
}

// ------------------------------------------------------------------ questions
function useSaveQuestions(itvId: number) {
  const timer = useRef<number | undefined>(undefined);
  return useCallback((qs: IQuestion[]) => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => api(`/employer/interviews/${itvId}/questions`, { questions: qs }).catch(() => undefined), 600);
  }, [itvId]);
}

function QuestionList({ qs, setQs, live, startedAt }: { qs: IQuestion[]; setQs: (q: IQuestion[]) => void; live?: boolean; startedAt?: number }) {
  const { t } = useI18n();
  const [draft, setDraft] = useState('');
  const [open, setOpen] = useState<number | null>(null);
  const change = (i: number, patch: Partial<IQuestion>) => setQs(qs.map((q, j) => (j === i ? { ...q, ...patch } : q)));
  const current = live ? qs.findIndex((q) => !q.asked) : -1;
  return (
    <div className="iv-questions">
      {qs.length === 0 && <p className="muted small">{t('iv_no_questions')}</p>}
      {qs.map((q, i) => (
        <div key={q.id || i} className={'iv-q' + (q.asked ? ' asked' : '') + (i === current ? ' current' : '') + (q.covered && !q.asked ? ' covered' : '')}>
          <div className="iv-q-main">
            {live ? (
              <button className={'iv-check' + (q.asked ? ' on' : '')} aria-label={t('iv_mark_asked')}
                onClick={() => change(i, { asked: !q.asked, asked_at: !q.asked && startedAt ? Math.round((Date.now() - startedAt) / 1000) : q.asked_at })}>
                {q.asked ? <Check size={14} /> : i + 1}
              </button>
            ) : <span className="iv-num">{i + 1}</span>}
            <div className="col" style={{ gap: 2, flex: 1, minWidth: 0 }} onClick={() => live && setOpen(open === i ? null : i)}>
              <span>{q.text}</span>
              <span className="muted small">
                {q.area && <span className="iv-area">{t(('iv_area_' + q.area) as Key)}</span>}
                {q.source === 'own' ? t('iv_own') : <><Sparkles size={11} /> AI</>}
                {q.why ? ` · ${q.why}` : ''}
                {q.covered && !q.asked ? ` · ${t('iv_covered')}` : ''}
              </span>
            </div>
            {!live && <button className="icon-btn" aria-label={t('delete')} onClick={() => setQs(qs.filter((_, j) => j !== i))}><Trash2 size={15} /></button>}
          </div>
          {live && (open === i || q.asked) && (
            <div className="iv-q-score">
              <span className="stars">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button key={n} className={n <= (q.rating || 0) ? 'on' : ''} onClick={() => change(i, { rating: n === q.rating ? null : n, asked: true })}>★</button>
                ))}
              </span>
              <input placeholder={t('iv_quick_note')} defaultValue={q.note || ''} onBlur={(e) => e.target.value !== (q.note || '') && change(i, { note: e.target.value })} />
            </div>
          )}
        </div>
      ))}
      <div className="row iv-add">
        <input value={draft} placeholder={t('iv_add_question')} onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && draft.trim()) { setQs([...qs, { text: draft.trim(), source: 'own', area: 'skills' }]); setDraft(''); } }} />
        <button className="btn soft" aria-label={t('iv_add_question')} disabled={!draft.trim()} onClick={() => { setQs([...qs, { text: draft.trim(), source: 'own', area: 'skills' }]); setDraft(''); }}><Plus size={15} /></button>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ before the call
function PrepRoom({ itv, setItv, reload }: { itv: Interview; setItv: (i: Interview) => void; reload: () => void }) {
  const { t, lang } = useI18n();
  const toast = useToast();
  const [qs, setQsRaw] = useState<IQuestion[]>(itv.questions);
  const [busy, setBusy] = useState('');
  const save = useSaveQuestions(itv.id);
  const qsRef = useRef(qs);
  qsRef.current = qs;
  const setQs = (q: IQuestion[]) => { setQsRaw(q); save(q); };
  useEffect(() => {
    const timer = window.setInterval(reload, 5000); // is the candidate there yet?
    return () => window.clearInterval(timer);
  }, [reload]);
  const generate = async () => {
    setBusy('gen');
    try {
      // keep the questions typed while the AI was writing
      const typed = qsRef.current.filter((q) => q.source === 'own' && !q.id);
      const out = await api<{ questions: IQuestion[] }>(`/employer/interviews/${itv.id}/questions/generate`, { lang });
      const merged = [...out.questions, ...typed.filter((q) => !out.questions.some((x) => x.text === q.text))];
      setQs(merged);
    } catch (e: any) { toast(e.message, 'bad'); }
    setBusy('');
  };
  const asked = useRef(false);
  useEffect(() => {
    if (!itv.questions.length && !asked.current) { asked.current = true; generate(); }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const start = async () => {
    setBusy('start');
    try {
      await api(`/employer/interviews/${itv.id}/questions`, { questions: qs });
      const out = await api<{ interview: Interview }>(`/employer/interviews/${itv.id}/start`, {});
      setItv(out.interview);
    } catch (e: any) { toast(e.message, 'bad'); setBusy(''); }
  };
  const sendLink = async () => {
    setBusy('send');
    try { await api(`/employer/interviews/${itv.id}/send-link`, {}); toast(t('iv_link_sent')); } catch (e: any) { toast(e.message, 'bad'); }
    setBusy('');
  };
  const copy = () => copyText(itv.join_url).then((ok) => toast(t(ok ? 'copied' : 'copy_failed'), ok ? 'good' : 'bad'));
  const share = () => (navigator.share ? navigator.share({ title: itv.job.title, url: itv.join_url }).catch(() => undefined) : copy());
  return (
    <div className="page iv-page">
      <div className="page-head"><h1 className="page-title">{t('iv_title')}</h1></div>
      <CandidateHead itv={itv} />
      <div className="iv-grid">
        <section className="card iv-card">
          <div className="row between">
            <h3><ClipboardList size={17} className="ico" /> {t('iv_questions')}</h3>
            <button className="btn small-btn soft" disabled={busy === 'gen'} onClick={generate}>
              {busy === 'gen' ? <RefreshCw size={14} className="spin" /> : <Sparkles size={14} />} {t('iv_generate')}
            </button>
          </div>
          <p className="muted small">{t('iv_questions_hint')}</p>
          {busy === 'gen' && !qs.length ? <p className="muted small">{t('iv_generating')}</p> : <QuestionList qs={qs} setQs={setQs} />}
        </section>
        <section className="card iv-card iv-invite-card">
          <h3><Link2 size={17} className="ico" /> {t('iv_invite')}</h3>
          <p className="muted small">{t('iv_invite_hint')}</p>
          <div className="iv-link"><span>{itv.join_url}</span></div>
          <div className="row">
            <button className="btn soft" disabled={busy === 'send'} onClick={sendLink}><Send size={15} /> {t('iv_send_whatsapp')}</button>
            <button className="btn" onClick={share}><Share2 size={15} /> {t('share')}</button>
            <button className="btn ghost" onClick={copy}><Copy size={15} /> {t('copy')}</button>
          </div>
          <div className={'iv-guest ' + (itv.guest_online ? 'on' : '')}>
            {itv.guest_online ? <Wifi size={15} /> : <WifiOff size={15} />}
            {itv.guest_online ? t('iv_guest_waiting') : itv.guest_agreed ? t('iv_guest_left') : t('iv_guest_not_yet')}
          </div>
          {itv.scheduled_at && <p className="small muted">{t('iv_booked_for')} {localTime(itv.scheduled_at, lang)}</p>}
          <ul className="iv-facts small muted">
            <li><ShieldCheck size={14} /> {t('iv_fact_p2p')}</li>
            <li><CircleDot size={14} /> {t('iv_fact_record')}</li>
            <li><Bot size={14} /> {itv.stt ? t('iv_fact_ai') : t('iv_fact_no_stt')}</li>
          </ul>
          <button className="btn primary big" disabled={busy === 'start'} onClick={start}><Video size={17} /> {t('iv_start')}</button>
        </section>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ during the call
function LiveRoom({ itv, setItv }: { itv: Interview; setItv: (i: Interview) => void }) {
  const { t } = useI18n();
  const toast = useToast();
  const localRef = useRef<HTMLVideoElement>(null);
  const remoteRef = useRef<HTMLVideoElement>(null);
  const callRef = useRef<InterviewCall | null>(null);
  const recRef = useRef<CallRecorder | null>(null);
  const chunkers = useRef<SpeechChunker[]>([]);
  const remoteChunker = useRef<SpeechChunker | null>(null);
  const remoteStream = useRef<MediaStream | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const startedAt = useRef(itv.started_at ? new Date(itv.started_at.replace(' ', 'T') + 'Z').getTime() : Date.now());
  const [state, setState] = useState<CallState>('idle');
  const [camError, setCamError] = useState('');
  const [mic, setMic] = useState(true);
  const [cam, setCam] = useState(true);
  const [now, setNow] = useState(Date.now());
  const [tab, setTab] = useState<'q' | 'ai' | 'tx' | 'notes'>('q');
  const [qs, setQsRaw] = useState<IQuestion[]>(itv.questions);
  const [rows, setRows] = useState<IRow[]>(itv.transcript);
  const [live, setLive] = useState<ILive>(itv.live || {});
  const [notes, setNotes] = useState(itv.notes);
  const [ending, setEnding] = useState('');
  const [upload, setUpload] = useState(0);
  const save = useSaveQuestions(itv.id);
  const setQs = (q: IQuestion[]) => { setQsRaw(q); save(q); };

  const sendSpeech = useCallback(async (who: 'interviewer' | 'candidate', blob: Blob, at: number) => {
    try {
      const out = await api<{ rows: IRow[]; live: ILive | null }>(`/employer/interviews/${itv.id}/speech`, {
        who, at: Math.max(0, Math.round((at - startedAt.current) / 1000)), audio: await blobToBase64(blob), mime: blob.type,
      });
      if (out.rows.length) setRows((r) => [...r, ...out.rows].sort((a, b) => a.t - b.t));
      if (out.live) setLive(out.live);
    } catch { /* a lost piece of transcript must not disturb the call */ }
  }, [itv.id]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      let local: MediaStream;
      try {
        local = await openCamera();
      } catch (e: any) {
        setCamError(e?.message || 'camera');
        return;
      }
      if (cancelled) { local.getTracks().forEach((x) => x.stop()); return; }
      streamRef.current = local;
      if (localRef.current) localRef.current.srcObject = local;
      const rec = new CallRecorder(local, () => remoteRef.current, () => localRef.current);
      recRef.current = rec;
      if (itv.stt) {
        const mine = new SpeechChunker(local, (b, at) => sendSpeech('interviewer', b, at));
        mine.start();
        chunkers.current.push(mine);
      }
      const call = new InterviewCall({
        base: `/employer/interviews/${itv.id}`, side: 'host', local,
        onRemote: (stream) => {
          if (remoteRef.current) remoteRef.current.srcObject = stream;
          rec.setRemote(stream);
          if (!rec.running) rec.start();
          if (itv.stt && remoteStream.current !== stream) {
            remoteStream.current = stream;
            remoteChunker.current?.stop();
            const theirs = new SpeechChunker(stream, (b, at) => sendSpeech('candidate', b, at));
            theirs.start();
            remoteChunker.current = theirs;
          }
        },
        onState: setState,
      });
      callRef.current = call;
      call.start().catch((e) => toast(e.message, 'bad'));
    })();
    const tick = window.setInterval(() => setNow(Date.now()), 1000);
    const leave = (e: BeforeUnloadEvent) => { e.preventDefault(); };
    window.addEventListener('beforeunload', leave);
    return () => {
      cancelled = true;
      window.clearInterval(tick);
      window.removeEventListener('beforeunload', leave);
      chunkers.current.forEach((c) => c.stop());
      remoteChunker.current?.stop();
      callRef.current?.stop();
      streamRef.current?.getTracks().forEach((x) => x.stop());
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const toggle = (kind: 'audio' | 'video') => {
    const on = kind === 'audio' ? !mic : !cam;
    streamRef.current?.getTracks().filter((x) => x.kind === kind).forEach((x) => (x.enabled = on));
    (kind === 'audio' ? setMic : setCam)(on);
  };

  const refreshAi = async () => {
    try {
      const out = await api<{ live: ILive; questions: IQuestion[] }>(`/employer/interviews/${itv.id}/live`, {});
      setLive(out.live || {});
      setQsRaw((cur) => cur.map((q, i) => ({ ...q, covered: out.questions[i]?.covered })));
    } catch (e: any) { toast(e.message, 'bad'); }
  };

  const end = async () => {
    if (!window.confirm(t('iv_end_confirm'))) return;
    setEnding('end');
    chunkers.current.forEach((c) => c.stop());
    remoteChunker.current?.stop();
    await api(`/employer/interviews/${itv.id}/questions`, { questions: qs }).catch(() => undefined);
    await api(`/employer/interviews/${itv.id}/notes`, { notes }).catch(() => undefined);
    let out = await api<{ interview: Interview }>(`/employer/interviews/${itv.id}/end`, {});
    callRef.current?.stop();
    const recording = await recRef.current?.stop();
    streamRef.current?.getTracks().forEach((x) => x.stop());
    if (recording && recording.blob.size > 1000) {
      setEnding('upload');
      try {
        const up = await api<{ upload: UploadInstructions }>(`/employer/interviews/${itv.id}/recording`, { mime: recording.blob.type });
        await uploadVideo(up.upload, recording.blob, setUpload);
        out = await api<{ interview: Interview }>(`/employer/interviews/${itv.id}/recording/done`, { duration: recording.seconds });
      } catch (e: any) {
        toast(t('iv_upload_failed') + ' ' + e.message, 'bad');
      }
    }
    setItv(out.interview);
  };

  const elapsed = Math.max(0, Math.round((now - startedAt.current) / 1000));
  const followUps = live.follow_ups || [];
  return (
    <div className="iv-live">
      <div className="iv-stage">
        <video ref={remoteRef} className="iv-remote" autoPlay playsInline />
        {state !== 'connected' && (
          <div className="iv-wait">
            <Users size={30} />
            <strong>{state === 'reconnecting' ? t('iv_reconnecting') : state === 'connecting' ? t('iv_connecting') : t('iv_waiting_guest')}</strong>
            <span className="small">{t('iv_waiting_hint')}</span>
            {camError && <span className="error small">{t('cam_error')} {camError}</span>}
          </div>
        )}
        <video ref={localRef} className="iv-self" autoPlay playsInline muted />
        <div className="iv-top">
          <span className="iv-rec"><CircleDot size={13} /> {recRef.current?.running ? 'REC' : t('iv_rec_soon')} · {mmss(elapsed)}</span>
          <span className="iv-pill"><ShieldCheck size={13} /> {t('iv_p2p')}</span>
        </div>
        <div className="iv-controls">
          <button className={'iv-ctl' + (mic ? '' : ' off')} onClick={() => toggle('audio')} aria-label={t('iv_mic')}>{mic ? <Mic size={20} /> : <MicOff size={20} />}</button>
          <button className={'iv-ctl' + (cam ? '' : ' off')} onClick={() => toggle('video')} aria-label={t('iv_camera')}>{cam ? <Video size={20} /> : <VideoOff size={20} />}</button>
          <button className="iv-ctl end" disabled={!!ending} onClick={end}><PhoneOff size={20} /> <span>{t('iv_end')}</span></button>
        </div>
        {ending && (
          <div className="iv-wait solid">
            <RefreshCw size={26} className="spin" />
            <strong>{ending === 'upload' ? `${t('iv_saving_recording')} ${upload}%` : t('iv_ending')}</strong>
          </div>
        )}
      </div>
      <aside className="iv-side">
        <div className="tabs iv-tabs">
          <button className={'tab' + (tab === 'q' ? ' on' : '')} onClick={() => setTab('q')}><ClipboardList size={15} /> {t('iv_questions')}</button>
          <button className={'tab' + (tab === 'ai' ? ' on' : '')} onClick={() => setTab('ai')}><Lightbulb size={15} /> {t('iv_ai_tab')}{followUps.length ? ` · ${followUps.length}` : ''}</button>
          <button className={'tab' + (tab === 'tx' ? ' on' : '')} onClick={() => setTab('tx')}><FileText size={15} /> {t('iv_transcript')}</button>
          <button className={'tab' + (tab === 'notes' ? ' on' : '')} onClick={() => setTab('notes')}><NotebookPen size={15} /> {t('notes')}</button>
        </div>
        <div className="iv-side-body">
          {tab === 'q' && <QuestionList qs={qs} setQs={setQs} live startedAt={startedAt.current} />}
          {tab === 'ai' && (
            <div className="iv-ai">
              <div className="row between">
                <span className="muted small"><Sparkles size={12} /> {t('iv_ai_hint')}</span>
                <button className="btn tiny soft" onClick={refreshAi}><RefreshCw size={13} /> {t('iv_refresh')}</button>
              </div>
              {!itv.stt && <p className="small warn-text">{t('iv_fact_no_stt')}</p>}
              <h4 className="section-label">{t('iv_follow_ups')}</h4>
              {followUps.length === 0 && <p className="muted small">{t('iv_ai_empty')}</p>}
              {followUps.map((f, i) => (
                <div key={i} className="iv-follow">
                  <span>{f}</span>
                  <button className="btn tiny" onClick={() => { setQs([...qs, { text: f, source: 'own', area: 'skills', asked: true, asked_at: elapsed }]); toast(t('iv_added')); }}><Plus size={13} /> {t('iv_ask')}</button>
                </div>
              ))}
              {!!live.notes?.length && <><h4 className="section-label">{t('iv_heard')}</h4><ul className="iv-notes">{live.notes.map((n, i) => <li key={i}>{n}</li>)}</ul></>}
              {!!live.flags?.length && <><h4 className="section-label">{t('iv_check')}</h4><ul className="iv-notes warn">{live.flags.map((n, i) => <li key={i}>{n}</li>)}</ul></>}
            </div>
          )}
          {tab === 'tx' && <Transcript rows={rows} />}
          {tab === 'notes' && (
            <textarea className="iv-notes-box" rows={12} value={notes} placeholder={t('iv_notes_hint')} onChange={(e) => setNotes(e.target.value)}
              onBlur={() => api(`/employer/interviews/${itv.id}/notes`, { notes }).catch(() => undefined)} />
          )}
        </div>
      </aside>
    </div>
  );
}

export function Transcript({ rows }: { rows: IRow[] }) {
  const { t } = useI18n();
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }); }, [rows.length]);
  if (!rows.length) return <p className="muted small">{t('iv_transcript_empty')}</p>;
  return (
    <div className="iv-tx">
      {rows.map((r, i) => (
        <p key={i} className={r.who}>
          <span className="iv-tx-who">{mmss(r.t)} · {r.who === 'interviewer' ? t('iv_interviewer') : t('iv_candidate')}</span>
          {r.text}
        </p>
      ))}
      <div ref={end} />
    </div>
  );
}

// ------------------------------------------------------------------ after the call
export function ReportView({ report, questions }: { report: IReport; questions: IQuestion[] }) {
  const { t } = useI18n();
  return (
    <div className="iv-report">
      {report.summary && <p className="iv-summary">{report.summary}</p>}
      {!!report.criteria?.length && (
        <div className="iv-criteria">
          {report.criteria.map((c) => (
            <div key={c.key} className="iv-crit">
              <div className="row between"><strong className="small">{t(('iv_area_' + c.key) as Key)}</strong><span className="small">{c.score ? `${c.score}/5` : t('iv_not_covered')}</span></div>
              <div className="bar"><span style={{ width: `${(c.score / 5) * 100}%` }} /></div>
              {c.evidence && <span className="muted small">“{c.evidence}”</span>}
            </div>
          ))}
        </div>
      )}
      <div className="iv-two">
        {!!report.highlights?.length && <div><h4 className="section-label good-text">{t('iv_highlights')}</h4><ul>{report.highlights.map((x, i) => <li key={i}>{x}</li>)}</ul></div>}
        {!!report.concerns?.length && <div><h4 className="section-label warn-text">{t('iv_concerns')}</h4><ul>{report.concerns.map((x, i) => <li key={i}>{x}</li>)}</ul></div>}
      </div>
      {!!report.answers?.length && (
        <>
          <h4 className="section-label">{t('iv_answers')}</h4>
          {report.answers.map((a, i) => <div key={i} className="iv-answer"><strong className="small">{a.question}</strong><p className="small">{a.answer}</p></div>)}
        </>
      )}
      {!report.answers?.length && questions.filter((q) => q.asked).length > 0 && (
        <>
          <h4 className="section-label">{t('iv_answers')}</h4>
          {questions.filter((q) => q.asked).map((q, i) => (
            <div key={i} className="iv-answer"><strong className="small">{q.text}</strong>
              <p className="small">{q.rating ? '★'.repeat(q.rating) + ' ' : ''}{q.note}</p></div>
          ))}
        </>
      )}
      {!!report.next_steps?.length && <><h4 className="section-label">{t('iv_next_steps')}</h4><ul>{report.next_steps.map((x, i) => <li key={i}>{x}</li>)}</ul></>}
      <p className="muted small"><Sparkles size={12} /> {report.source === 'ai' ? t('iv_ai_disclaimer') : t('iv_rules_disclaimer')}</p>
    </div>
  );
}

function AfterRoom({ itv, setItv }: { itv: Interview; setItv: (i: Interview) => void }) {
  const { t, lang } = useI18n();
  const toast = useToast();
  const [busy, setBusy] = useState('');
  const [notes, setNotes] = useState(itv.notes);
  const [shareOpen, setShareOpen] = useState(false);
  const [showTx, setShowTx] = useState(false);
  const makeReport = async () => {
    setBusy('report');
    try {
      const out = await api<{ interview: Interview }>(`/employer/interviews/${itv.id}/report`, { notes, lang });
      setItv(out.interview);
    } catch (e: any) { toast(e.message, 'bad'); }
    setBusy('');
  };
  useEffect(() => { if (!itv.report?.summary) makeReport(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const rec = itv.recording;
  return (
    <div className="page iv-page">
      <div className="page-head">
        <h1 className="page-title">{t('iv_done_title')}</h1>
        <button className="btn primary" onClick={() => setShareOpen(true)}><Send size={15} /> {t('iv_send_manager')}</button>
      </div>
      <CandidateHead itv={itv} />
      <p className="muted small">{itv.started_at && localTime(itv.started_at, lang)} · {mmss(itv.duration_seconds)} · {itv.host}</p>
      <div className="iv-grid wide-left">
        <section className="card iv-card">
          <div className="row between">
            <h3><Sparkles size={17} className="ico" /> {t('iv_summary')}</h3>
            <button className="btn small-btn soft" disabled={busy === 'report'} onClick={makeReport}>
              <RefreshCw size={14} className={busy === 'report' ? 'spin' : ''} /> {itv.report?.summary ? t('iv_rewrite') : t('iv_write_summary')}
            </button>
          </div>
          {busy === 'report' && !itv.report?.summary ? <p className="muted">{t('iv_writing')}</p> : <ReportView report={itv.report || {}} questions={itv.questions} />}
        </section>
        <div className="col" style={{ gap: 14 }}>
          <section className="card iv-card">
            <h3><Star size={17} className="ico" /> {t('iv_your_score')}</h3>
            <p className="muted small">{t('iv_your_score_hint')}</p>
            <ScorecardPanel app={itv.applicant} onUpdate={(a) => setItv({ ...itv, applicant: a })} />
            <textarea rows={4} value={notes} placeholder={t('iv_notes_hint')} onChange={(e) => setNotes(e.target.value)}
              onBlur={() => api(`/employer/interviews/${itv.id}/notes`, { notes }).catch(() => undefined)} />
          </section>
          <section className="card iv-card">
            <h3><Video size={17} className="ico" /> {t('iv_recording')}</h3>
            {rec?.play_url ? <video className="iv-playback" src={serverUrl(rec.play_url)} controls playsInline preload="metadata" /> : <p className="muted small">{t('iv_no_recording')}</p>}
            <button className="btn ghost small-btn" onClick={() => setShowTx(!showTx)}><FileText size={14} /> {t('iv_transcript')} ({itv.transcript.length})</button>
            {showTx && <Transcript rows={itv.transcript} />}
          </section>
          {itv.shared_log && <p className="muted small iv-log">{itv.shared_log}</p>}
        </div>
      </div>
      <ShareSheet itv={itv} open={shareOpen} onClose={() => setShareOpen(false)} onDone={setItv} />
    </div>
  );
}

function ShareSheet({ itv, open, onClose, onDone }: { itv: Interview; open: boolean; onClose: () => void; onDone: (i: Interview) => void }) {
  const { t } = useI18n();
  const toast = useToast();
  const [team, setTeam] = useState<{ id: number; name: string; role: string; me: boolean }[]>([]);
  const [picked, setPicked] = useState<number[]>([]);
  const [emails, setEmails] = useState('');
  const [note, setNote] = useState('');
  const [url, setUrl] = useState(itv.report_url || '');
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (open) api<{ members: any[] }>('/employer/team').then((x) => setTeam(x.members.filter((m) => !m.me))).catch(() => undefined); }, [open]);
  const send = async (linkOnly = false) => {
    setBusy(true);
    try {
      const out = await api<{ url: string; sent: string[]; interview: Interview }>(`/employer/interviews/${itv.id}/share`, {
        member_ids: linkOnly ? [] : picked, emails: linkOnly ? [] : emails.split(/[,\s;]+/).filter(Boolean), note, link_only: linkOnly,
      });
      setUrl(out.url);
      onDone(out.interview);
      if (out.sent.length) toast(t('iv_sent_to') + ' ' + out.sent.join(', '));
    } catch (e: any) { toast(e.message, 'bad'); }
    setBusy(false);
  };
  return (
    <Sheet open={open} title={t('iv_send_manager')} onClose={onClose} footer={false}>
      <p className="muted small">{t('iv_pack_hint')}</p>
      {team.length > 0 && (
        <>
          <h4 className="section-label">{t('iv_team')}</h4>
          {team.map((m) => (
            <label key={m.id} className="consent-row">
              <input type="checkbox" checked={picked.includes(m.id)} onChange={() => setPicked(picked.includes(m.id) ? picked.filter((x) => x !== m.id) : [...picked, m.id])} />
              <span>{m.name} <span className="muted small">· {m.role}</span></span>
            </label>
          ))}
        </>
      )}
      <h4 className="section-label">{t('iv_by_email')}</h4>
      <input value={emails} placeholder="manager@company.com" onChange={(e) => setEmails(e.target.value)} inputMode="email" />
      <textarea rows={2} value={note} placeholder={t('iv_note_manager')} onChange={(e) => setNote(e.target.value)} />
      <div className="row">
        <button className="btn primary" disabled={busy || (!picked.length && !emails.trim())} onClick={() => send()}><Send size={15} /> {t('send')}</button>
        <button className="btn ghost" disabled={busy} onClick={() => send(true)}><Link2 size={15} /> {t('iv_just_link')}</button>
      </div>
      {url && (
        <div className="iv-link">
          <span>{url}</span>
          <button className="btn tiny" onClick={() => copyText(url).then((ok) => toast(t(ok ? 'copied' : 'copy_failed'), ok ? 'good' : 'bad'))}><Copy size={13} /> {t('copy')}</button>
        </div>
      )}
      {url && <p className="muted small">{t('iv_link_30_days')}</p>}
    </Sheet>
  );
}
