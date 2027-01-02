import { Archive, Columns3, Copy, Layers, Megaphone, PencilLine, Sparkles, Star } from 'lucide-react';
import ScreeningLink from '../../components/ScreeningLink';
import CvInvites from '../../components/CvInvites';
import { htmlToText } from '../../text';
import { shareOrigin } from '../../native';
import ErrorNote from '../../components/ErrorNote';
import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import QRCode from 'qrcode';
import { api, type Job } from '../../api';
import { jobStateText, label, useI18n, tr } from '../../i18n';
import JobCardView from './JobCard';
import Recommended from './Recommended';
import { PageSkeleton } from '../../components/ui';
import { useAuth } from '../../auth';
import { JobDetailsForm, JobVideoCard, PendingBanner } from './JobDetails';
import QuestionSets from '../../components/QuestionSets';

const fmt = (s: string) => new Date(s.replace(' ', 'T') + 'Z').toLocaleString(document.documentElement.lang === 'ar' ? 'ar-EG-u-nu-latn' : [], { dateStyle: 'medium', timeStyle: 'short' });

// Screen E2 (share kit) plus the job's pipeline, edits and round 2 slots.
export default function JobOverview() {
  const { id } = useParams();
  const { t } = useI18n();
  const { catalog } = useAuth();
  const nav = useNavigate();
  const [details, setDetails] = useState(false);
  const [picked, setTab] = useState<'' | 'share' | 'job' | 'times'>('');
  const [job, setJob] = useState<Job | null>(null);
  const [copied, setCopied] = useState(false);
  const [editing, setEditing] = useState(false);
  const [questions, setQuestions] = useState<string[]>([]);
  const [prompt, setPrompt] = useState('');
  const [slot, setSlot] = useState({ start: '', duration_minutes: 30, mode: 'in_person', location: '' });
  const [error, setError] = useState('');
  const [writing, setWriting] = useState(false);
  const qrRef = useRef<HTMLCanvasElement>(null);

  const load = () => api<{ job: Job }>(`/employer/jobs/${id}`).then((o) => {
    setJob(o.job);
    setQuestions((o.job.questions || []).map((q) => q.text));
    setPrompt(o.job.vesume_prompt || '');
  });
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);
  const link = job ? `${shareOrigin()}/j/${job.share_token}` : '';
  useEffect(() => {
    if (qrRef.current && link) QRCode.toCanvas(qrRef.current, link + '?src=qr', { width: 180, margin: 1 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [link, job?.state]);
  useEffect(() => {
    if (job && window.location.hash === '#slots') { setTab('times'); setTimeout(() => document.getElementById('slots')?.scrollIntoView({ block: 'center' })); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job?.id]);

  if (!job) return <PageSkeleton />;
  const c = job.counts || {};
  const stages: [number, string, string][] = [
    [c.sent || 0, tr('cnt_applied'), 'deck'],
    [c.shortlisted || 0, tr('cnt_shortlisted'), 'shortlist'],
    [c.answer_questions || 0, tr('cnt_answering'), 'shortlist?tab=asked'],
    [c.answers_sent || 0, tr('cnt_answered'), 'shortlist?tab=answered'],
    [c.round2 || 0, tr('cnt_round2'), 'shortlist?tab=round2'],
    ...(c.offer ? [[c.offer, t('tab_offer'), 'shortlist?tab=offer'] as [number, string, string]] : []),
    [c.hired || 0, tr('cnt_hired'), 'shortlist?tab=hired'],
  ];
  // A job nobody has applied to yet needs sharing; after that its details matter more
  const tab = (picked === 'share' && job.state !== 'published' ? '' : picked) || (job.state === 'published' && !stages.some(([n]) => n) ? 'share' : 'job');
  const duplicate = async () => {
    try {
      const out = await api<{ job: Job }>(`/employer/jobs/${job.id}/duplicate`, {});
      nav(`/employer/jobs/${out.job.id}/chat`);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const change = async (what: 'finish' | 'publish' | 'close') => {
    setError('');
    try {
      setJob((await api<{ job: Job }>(`/employer/jobs/${job.id}/${what}`, {})).job);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const writeDescription = async () => {
    setWriting(true);
    try {
      setJob((await api<{ job: Job }>(`/employer/jobs/${job.id}/description`, {})).job);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setWriting(false);
    }
  };

  const save = async () => {
    try {
      await api(`/employer/jobs/${job.id}`, { questions: questions.filter((q) => q.trim()), vesume_prompt: prompt }, 'PUT');
      setEditing(false);
      load();
    } catch (e: any) {
      setError(e.message);
    }
  };
  const addSlot = async () => {
    try {
      const start = new Date(slot.start).toISOString().replace('T', ' ').slice(0, 19);
      await api(`/employer/jobs/${job.id}/slots`, { slots: [{ ...slot, start }] });
      setSlot({ ...slot, start: '' });
      load();
    } catch (e: any) {
      setError(e.message);
    }
  };
  const delSlot = async (sid: number) => {
    await api(`/employer/jobs/${job.id}/slots/${sid}/delete`, {});
    load();
  };
  const downloadPoster = () => {
    const canvas = document.createElement('canvas');
    canvas.width = 1080;
    canvas.height = 1350;
    const g = canvas.getContext('2d')!;
    g.fillStyle = '#0f172a';
    g.fillRect(0, 0, 1080, 1350);
    g.fillStyle = '#ff4f5e';
    g.font = 'bold 64px system-ui';
    g.fillText("WE'RE HIRING", 80, 160);
    g.fillStyle = '#fff';
    g.font = 'bold 84px system-ui';
    g.fillText(job.title, 80, 280, 920);
    g.font = '44px system-ui';
    g.fillText(`${job.employer || ''}${job.area ? ' · ' + job.area.name : ''}`, 80, 360, 920);
    g.fillText(tr('poster_apply'), 80, 440, 920);
    g.drawImage(qrRef.current!, 330, 560, 420, 420);
    g.font = '36px system-ui';
    g.fillText(tr('scan_to_apply'), 430, 1050);
    g.fillStyle = '#94a3b8';
    g.fillText(link, 80, 1250, 920);
    const a = document.createElement('a');
    a.download = `jabjob-${job.share_token}.png`;
    a.href = canvas.toDataURL('image/png');
    a.click();
  };

  // 9:16 image for WhatsApp Status, Instagram/TikTok stories
  const downloadStory = () => {
    const W = 1080, H = 1920;
    const canvas = document.createElement('canvas');
    canvas.width = W;
    canvas.height = H;
    const g = canvas.getContext('2d')!;
    const grad = g.createLinearGradient(0, 0, W, H);
    grad.addColorStop(0, '#17202b');
    grad.addColorStop(0.65, '#2b3a4d');
    grad.addColorStop(1, '#d6272c');
    g.fillStyle = grad;
    g.fillRect(0, 0, W, H);
    const wrap = (text: string, x: number, y: number, max: number, lh: number) => {
      const words = text.split(' ');
      let line = '';
      for (const w of words) {
        if (g.measureText(line + w).width > max && line) { g.fillText(line.trim(), x, y); y += lh; line = ''; }
        line += w + ' ';
      }
      g.fillText(line.trim(), x, y);
      return y + lh;
    };
    g.fillStyle = '#ffffff';
    g.font = 'bold 54px system-ui';
    g.fillText('Jab Job', 90, 170);
    g.fillStyle = '#ff6b70';
    g.font = 'bold 70px system-ui';
    g.fillText(tr('poster_hiring'), 90, 420);
    g.fillStyle = '#ffffff';
    g.font = 'bold 104px system-ui';
    let y = wrap((job.headcount > 1 ? `${job.headcount} × ` : '') + job.title, 90, 560, 900, 118);
    g.font = '52px system-ui';
    g.fillStyle = '#cbd5e1';
    y = wrap(`${job.employer || ''}${job.area ? ' · ' + job.area.name : ''}`, 90, y + 20, 900, 64);
    g.fillStyle = '#ffffff';
    g.font = '46px system-ui';
    wrap(tr('story_no_cv'), 90, y + 40, 900, 60);
    g.fillStyle = '#ffffff';
    g.beginPath();
    g.roundRect(290, 1180, 500, 500, 36);
    g.fill();
    g.drawImage(qrRef.current!, 320, 1210, 440, 440);
    g.font = 'bold 44px system-ui';
    g.textAlign = 'center';
    g.fillText(tr('scan_to_apply'), W / 2, 1770);
    const a = document.createElement('a');
    a.download = `jabjob-story-${job.share_token}.png`;
    a.href = canvas.toDataURL('image/png');
    a.click();
  };
  const tiktokCaption = () => {
    const text = tr('tiktok_caption').replace('{title}', job.title).replace('{employer}', job.employer || '').replace('{link}', link + '?src=tiktok');
    navigator.clipboard.writeText(text).then(() => setCopied(true));
  };

  return (
    <div className="page">
      <div className="screen-head">
        <div>
          <h1 className="page-title">{job.headcount > 1 ? `${job.headcount} × ` : ''}{job.title}</h1>
          <div className="screen-sub">
            <span className={'tag ' + (job.state === 'published' ? 'good' : job.state === 'pending' ? 'warn' : 'muted')}>{jobStateText(job.state)}</span>
            {job.area?.name}
          </div>
        </div>
      </div>
      {job.state === 'pending' && <PendingBanner check={job.company_check} />}
      {job.state === 'closed' && (
        <div className="card warn-card">
          <strong>{job.filled ? tr('filled_title').replace('{n}', String(job.hired || 0)) : tr('closed_title')}</strong>
          <p className="small">{job.waiting ? tr('filled_waiting').replace('{n}', String(job.waiting)) : tr('closed_text')}</p>
          <div className="row">
            {!!job.waiting && (
              <button className="btn primary" onClick={() => confirm(tr('finish_q').replace('{n}', String(job.waiting))) && change('finish')}>{tr('finish_job')}</button>
            )}
            <button className="btn" onClick={() => change('publish')}>{tr('reopen_job')}</button>
          </div>
          <ErrorNote error={error} />
        </div>
      )}
      <Link className={'btn block ' + (c.sent ? 'primary' : '')} to={`/employer/jobs/${job.id}/deck`}>
        <Layers size={18} /> {t('review')}{c.sent ? ` · ${t('cnt_new').replace('{n}', String(c.sent))}` : ''}
      </Link>
      <div className="btn-pair">
        <Link className="btn" to={`/employer/jobs/${job.id}/shortlist`}><Star size={17} /> {t('shortlist')}</Link>
        <Link className="btn" to={`/employer/jobs/${job.id}/pipeline`}><Columns3 size={17} /> {t('pipeline')}</Link>
      </div>
      <div className="card stage-grid">
        {stages.map(([n, name, to]) => (
          <Link key={name} to={`/employer/jobs/${job.id}/${to}`} className={n ? '' : 'zero'}><b>{n}</b>{name}</Link>
        ))}
      </div>
      <div className="segmented">
        {job.state === 'published' && <button className={tab === 'share' ? 'on' : ''} onClick={() => setTab('share')}>{t('share_kit')}</button>}
        <button className={tab === 'job' ? 'on' : ''} onClick={() => setTab('job')}>{t('tab_job_details')}</button>
        <button className={tab === 'times' ? 'on' : ''} onClick={() => setTab('times')}>{t('tab_times')}</button>
      </div>
      <div className="narrow-page job-panels">
        <div hidden={tab !== 'job'}>
          {details && catalog ? (
            <JobDetailsForm job={job} catalog={catalog} onCancel={() => setDetails(false)} onSaved={(j) => { setJob(j); setDetails(false); }} />
          ) : editing ? (
            <div className="card">
              <label>{t('vesume_prompt')}<textarea rows={3} value={prompt} onChange={(e) => setPrompt(e.target.value)} /></label>
              <div className="small"><b>{t('questions')}</b></div>
              {questions.map((q, i) => (
                <div className="row" key={i}>
                  <textarea rows={2} value={q} onChange={(e) => setQuestions(questions.map((x, j) => (j === i ? e.target.value : x)))} />
                  <button className="link danger" onClick={() => setQuestions(questions.filter((_, j) => j !== i))}>✕</button>
                </div>
              ))}
              {questions.length < 5 && <button className="link" onClick={() => setQuestions([...questions, ''])}>{tr('add_question')}</button>}
              <QuestionSets job={job} onApplied={(j) => { setJob(j); setQuestions((j.questions || []).map((q) => q.text)); }} />
              <div className="row">
                <button className="btn primary" onClick={save}>{t('save')}</button>
                <button className="btn ghost" onClick={() => setEditing(false)}>{tr('cancel')}</button>
              </div>
            </div>
          ) : (
            <>
              <JobCardView job={job} />
              {!htmlToText(job.description) && (
                <button className="btn block soft" disabled={writing} onClick={writeDescription}>
                  <Sparkles size={15} className="ico" /> {writing ? t('writing_jd') : t('write_jd')}
                </button>
              )}
              <div className="row">
                <button className="link" onClick={() => setDetails(true)}><PencilLine size={14} /> {t('edit_details')}</button>
                <button className="link" onClick={() => setEditing(true)}>{tr('edit_prompt')}</button>
                <Link className="link" to={`/employer/jobs/${job.id}/chat`}>{t('js_edit_slides')}</Link>
              </div>
            </>
          )}
          <JobVideoCard job={job} onChange={setJob} />
          <div className="list-card">
            <button className="list-row" onClick={duplicate}><span className="row-icon"><Copy size={18} /></span><span className="row-main"><span className="row-title">{t('duplicate')}</span></span></button>
            {job.state === 'published' && (
              <button className="list-row danger" onClick={() => confirm(tr('close_job_q')) && change('close')}>
                <span className="row-icon"><Archive size={18} /></span><span className="row-main"><span className="row-title">{tr('close_job')}</span></span>
              </button>
            )}
          </div>
        </div>
        <div hidden={tab !== 'share'}>
          {job.state === 'published' && <ScreeningLink job={job} onAddQuestions={() => { setTab('job'); setDetails(false); setEditing(true); }} />}
          {job.state === 'published' && <CvInvites job={job} />}
          <div className="card share-kit">
            <h3><Megaphone size={18} className="ico" /> {t('public_link')}</h3>
            <p className="small muted">{t('public_link_help')}</p>
            <div className="row">
              <input readOnly value={link} />
              <button className="btn" onClick={() => navigator.clipboard.writeText(link).then(() => setCopied(true))}>{copied ? t('copied') : t('copy_link')}</button>
            </div>
            <div className="row">
              <canvas ref={qrRef} />
              <div className="col">
                <a className="btn" target="_blank" rel="noreferrer"
                  href={`https://wa.me/?text=${encodeURIComponent(tr('wa_hiring').replace('{title}', job.title).replace('{link}', link + '?src=whatsapp'))}`}>WhatsApp</a>
                <button className="btn" onClick={downloadPoster}>{tr('qr_poster')}</button>
                <button className="btn" onClick={downloadStory}>{tr('story_image')}</button>
                <button className="btn" onClick={tiktokCaption}>{tr('tiktok_copy')}</button>
              </div>
            </div>
          </div>
          {job.state === 'published' && <Recommended jobId={job.id} />}
        </div>
        <div hidden={tab !== 'times'}>
          <div className="card" id="slots">
            <h3>{tr('round2_slots')}</h3>
            {(job.slots || []).map((s) => (
              <div key={s.id} className="row between small">
                <span>{fmt(s.start)} · {tr('n_min').replace('{n}', String(s.duration_minutes))} · {label(s.mode)} {s.location || ''}</span>
                {s.booked ? <span className="tag good">{t('booked')}</span> : <button className="link danger" onClick={() => delSlot(s.id)}>✕</button>}
              </div>
            ))}
            <div className="slot-form">
              <input type="datetime-local" value={slot.start} onChange={(e) => setSlot({ ...slot, start: e.target.value })} />
              <select value={slot.mode} onChange={(e) => setSlot({ ...slot, mode: e.target.value })}>
                <option value="in_person">{label('in_person')}</option>
                <option value="video">{label('video')}</option>
              </select>
              <input placeholder={slot.mode === 'video' ? tr('video_link_optional') : tr('address_or_link')} value={slot.location} onChange={(e) => setSlot({ ...slot, location: e.target.value })} />
              {slot.mode === 'video' && <span className="muted small">{tr('video_link_auto')}</span>}
              <button className="btn" disabled={!slot.start} onClick={addSlot}>{t('add_slot')}</button>
            </div>
          </div>
        </div>
      </div>
      {job.state !== 'closed' && <ErrorNote error={error} />}
    </div>
  );
}
