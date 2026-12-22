import { Loader2, Sparkles, Timer, Undo2 } from 'lucide-react';
import Dictate from '../../components/Dictate';
import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api, cvInvite, uploadVideo, type Application, type Job, type UploadInstructions, type Video } from '../../api';
import { useAuth } from '../../auth';
import { Chips } from '../../components/Chips';
import HintBox from '../../components/HintBox';
import Recorder, { type Take } from '../../components/Recorder';
import { PaceGauge, ScriptFit, countWords, usePace } from '../../components/Pace';

// Vesume length limits (seconds); the camera stops by itself at the maximum.
const MIN_S = 30;
const MAX_S = 60;
import VideoPlayer from '../../components/VideoPlayer';
import { useI18n, tr } from '../../i18n';
import { PageSkeleton } from '../../components/ui';
import SearchPicker, { titleOptions } from '../../components/SearchPicker';

// Screens C4 (script), C4b (record with teleprompter) and C5 (review and publish).
export default function VesumeNew() {
  const { catalog } = useAuth();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [params] = useSearchParams();
  const jobToken = params.get('job');
  const [roleId, setRoleId] = useState<number | null>(Number(params.get('role')) || null);
  const [script, setScript] = useState('');
  const [wpm, setWpm] = usePace();
  const [spoken, setSpoken] = useState(lang === 'ar' ? 'ar' : 'en');
  const [step, setStep] = useState<'script' | 'record' | 'upload' | 'review'>('script');
  const [progress, setProgress] = useState(0);
  const [video, setVideo] = useState<Video | null>(null);
  const [accept, setAccept] = useState<number[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [polishing, setPolishing] = useState(false);
  const [before, setBefore] = useState<string | null>(null);
  const [aiUsed, setAiUsed] = useState(false);
  const [job, setJob] = useState<Job | null>(null);
  useEffect(() => {
    if (jobToken) api<{ job: Job }>(`/public/jobs/${jobToken}`).then((o) => setJob(o.job)).catch(() => undefined);
  }, [jobToken]);

  if (!catalog) return <PageSkeleton />;
  const role = catalog.roles.find((r) => r.id === roleId);

  // AI clean-up: rough or dictated notes -> the same words without fillers and repeats, in order,
  // cut to MAX_S. It adds nothing, so the candidate still sounds like themselves. Undo restores
  // their text; employers see a small "Script tidied by AI" note when it was used.
  const tidy = async () => {
    setPolishing(true);
    setError('');
    try {
      const out = await api<{ script: string }>('/candidate/script/tidy', { script, role_id: roleId, wpm });
      setBefore(script);
      setScript(out.script);
      setAiUsed(true);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setPolishing(false);
    }
  };
  const addSpoken = (text: string) => {
    setBefore(null);
    setScript((s) => (s.trim() ? s.trim() + '\n' + text : text));
  };

  const onAccept = async (take: Take, takeCount: number) => {
    setStep('upload');
    setError('');
    try {
      const created = await api<{ video: Video; upload: UploadInstructions }>('/candidate/videos', {
        kind: 'vesume', role_id: roleId, script, script_ai: aiUsed && !!script.trim(), language_code: spoken, mime_type: take.mimeType,
      });
      await uploadVideo(created.upload, take.blob, setProgress);
      const done = await api<{ video: Video }>(`/candidate/videos/${created.video.id}/complete`, {
        duration: take.duration, take_count: takeCount,
      });
      setVideo(done.video);
      setAccept((done.video.suggested_skills || []).map((s) => s.id));
      setStep('review');
    } catch (e: any) {
      setError(e.message);
      setStep('record');
    }
  };

  const publish = async () => {
    if (!video) return;
    setBusy(true);
    try {
      await api(`/candidate/videos/${video.id}/publish`, { accept_skill_ids: accept });
      if (jobToken) {
        const out = await api<{ application: Application }>('/candidate/apply', { share_token: jobToken, vesume_id: video.id, cv_invite: cvInvite(jobToken) });
        // Screening link: straight on to the job's questions. replace, so Back does not record twice.
        if (out.application.screening_open) nav(`/me/applications/${out.application.id}/answer`, { replace: true });
        else nav('/me/applications');
      } else nav('/me/vesumes');
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="page narrow-page">
      {step === 'script' && (
        <>
          <h2>{t('script_title')}</h2>
          <div className="limit-note"><Timer size={16} className="ico" /> {t('vesume_limit').replace(/\{min\}/g, String(MIN_S)).replace(/\{max\}/g, String(MAX_S))}</div>
          {job?.screening && <p className="muted small"><b>{t('screen_part').replace('{n}', '1')}</b> · {job.title}</p>}
          {(!jobToken || (job && !job.role)) && (
            <section>
              <h4>{t('pick_role')}</h4>
              <SearchPicker name="role" title={t('pick_role')} options={titleOptions(catalog)} categories={catalog.categories}
                value={roleId ? [roleId] : []} onChange={(v) => setRoleId((v[0] as number) || null)} />
            </section>
          )}
          {(role || job?.vesume_prompt) && (
            <div className="prompt-box">
              <div className="muted small">{tr('prompt')}</div>
              {job?.vesume_prompt || role?.vesume_prompt || t('generic_prompt').replace('{role}', role?.name || '')}
            </div>
          )}
          <p className="muted small">{t('script_help')}</p>
          <label>
            {t('spoken_language')}
            <select value={spoken} onChange={(e) => setSpoken(e.target.value)}>
              {catalog.languages.map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}
            </select>
          </label>
          <Dictate lang={spoken} onText={addSpoken} />
          <textarea
            rows={8}
            value={script}
            onChange={(e) => { setScript(e.target.value); setBefore(null); }}
            placeholder={tr('script_placeholder')}
            dir="auto"
            disabled={polishing}
          />
          {script.trim() && <ScriptFit words={countWords(script)} wpm={wpm} min={MIN_S} max={MAX_S} />}
          <button className="btn polish block" disabled={!script.trim() || polishing} onClick={tidy}>
            {polishing ? <><Loader2 size={16} className="ico spin" /> {t('polish_working')}</> : <><Sparkles size={16} className="ico" /> {t('tidy')}</>}
          </button>
          {before !== null && (
            <div className="polish-done row between">
              <span className="small">{t('polish_done').replace('{max}', String(MAX_S))}</span>
              <button className="link" onClick={() => { setScript(before); setBefore(null); setAiUsed(false); }}><Undo2 size={14} className="ico" /> {t('polish_undo')}</button>
            </div>
          )}
          <p className="muted tiny">{t('polish_note')}</p>
          <PaceGauge wpm={wpm} onChange={setWpm} className="light" />
          {error && <p className="error">{error}</p>}
          <button className="btn primary block" disabled={!roleId} onClick={() => setStep('record')}>{t('next')} →</button>
          <button className="link" disabled={!roleId} onClick={() => { setScript(''); setStep('record'); }}>{tr('record_no_script')}</button>
        </>
      )}
      {step === 'record' && (
        <>
          <Recorder mode="vesume" script={script} minSeconds={MIN_S} maxSeconds={MAX_S} onAccept={onAccept} onClose={() => setStep('script')} />
          {error && <p className="error">{error}</p>}
        </>
      )}
      {step === 'upload' && (
        <div className="center">
          <p>{progress < 100 ? `${t('uploading')} ${progress}%` : `${t('checking')}…`}</p>
          <div className="progress"><div style={{ width: `${progress}%` }} /></div>
        </div>
      )}
      {step === 'review' && video && (
        <>
          <h2>{role?.name}</h2>
          <VideoPlayer src={video.play_url} poster={video.thumb_url} vtt={video.captions_vtt} stamp={video.created} className="tall" />
          <HintBox video={video} />
          {video.feedback && <p className="small"><b>{t('feedback_private')}:</b> {video.feedback}</p>}
          {!!video.suggested_skills?.length && (
            <section>
              <h4 className="small">{t('suggested_skills')}</h4>
              <Chips options={video.suggested_skills} value={accept} onChange={(v) => setAccept(v as number[])} />
            </section>
          )}
          <div className="row">
            <button className="btn ghost" onClick={() => setStep('record')}>↺ {t('retake')}</button>
            <button className="btn primary" disabled={busy} onClick={publish}>
              {job?.screening ? t('screen_next_questions') : jobToken ? `${t('publish')} + ${t('apply_with_video')}` : t('publish')}
            </button>
          </div>
          {error && <p className="error">{error}</p>}
        </>
      )}
    </div>
  );
}
