import { Loader2, Sparkles, Timer, Undo2 } from 'lucide-react';
import Dictate from '../../components/Dictate';
import { useEffect, useState } from 'react';
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { api, uploadVideo, type UploadInstructions, type Video } from '../../api';
import { useAuth } from '../../auth';
import { Chips } from '../../components/Chips';
import HintBox from '../../components/HintBox';
import Recorder, { type Take } from '../../components/Recorder';
import { PaceGauge, ScriptFit, countWords, usePace } from '../../components/Pace';

// Vesume length limits (seconds); the camera stops by itself at the maximum.
const MIN_S = 30;
const MAX_S = 60;
import VideoPlayer from '../../components/VideoPlayer';
import { clearScriptDraft, saveScriptDraft, scriptDraft } from '../../scriptDraft';
import { useI18n, tr } from '../../i18n';
import { PageSkeleton } from '../../components/ui';
import SearchPicker, { titleOptions } from '../../components/SearchPicker';

// A job link never comes here: it has its own guided flow (JobInterview).
// Screens C4 (script), C4b (record with teleprompter) and C5 (review and publish).
export default function VesumeNew() {
  const { catalog, me } = useAuth();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [params] = useSearchParams();
  const jobToken = params.get('job');
  const [draft] = useState(() => scriptDraft(me?.id));
  const [roleId, setRoleId] = useState<number | null>(Number(params.get('role')) || draft?.roleId || null);
  const [script, setScript] = useState(draft?.script || '');
  const [wpm, setWpm] = usePace();
  const [spoken, setSpoken] = useState(draft?.spoken || (lang === 'ar' ? 'ar' : 'en'));
  const [step, setStep] = useState<'script' | 'record' | 'review'>('script');
  const [progress, setProgress] = useState(0);
  const [video, setVideo] = useState<Video | null>(null);
  const [takeUrl, setTakeUrl] = useState(''); // the recording still on this phone: plays at once, no download
  const [accept, setAccept] = useState<number[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [polishing, setPolishing] = useState(false);
  const [before, setBefore] = useState<string | null>(null);
  const [aiUsed, setAiUsed] = useState(!!draft?.aiUsed);

  useEffect(() => saveScriptDraft(me?.id, { script, roleId, spoken, aiUsed }), [me?.id, script, roleId, spoken, aiUsed]);

  if (jobToken) return <Navigate to={`/j/${jobToken}/interview`} replace />;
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
    setProgress(0);
    const created = await api<{ video: Video; upload: UploadInstructions }>('/candidate/videos', {
      kind: 'vesume', role_id: roleId, script, script_ai: aiUsed && !!script.trim(), language_code: spoken, mime_type: take.mimeType,
    });
    await uploadVideo(created.upload, take.blob, setProgress);
    const done = await api<{ video: Video }>(`/candidate/videos/${created.video.id}/complete`, {
      duration: take.duration, take_count: takeCount,
    });
    setVideo(done.video);
    setTakeUrl(take.url);
    setAccept((done.video.suggested_skills || []).map((s) => s.id));
    setStep('review');
  };

  const publish = async () => {
    if (!video) return;
    setBusy(true);
    try {
      await api(`/candidate/videos/${video.id}/publish`, { accept_skill_ids: accept });
      clearScriptDraft();
      nav('/me/vesumes');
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
          <section>
            <h4>{t('pick_role')}</h4>
            <SearchPicker name="role" title={t('pick_role')} options={titleOptions(catalog)} categories={catalog.categories}
              value={roleId ? [roleId] : []} onChange={(v) => setRoleId((v[0] as number) || null)} />
          </section>
          {role && (
            <div className="prompt-box">
              <div className="muted small">{tr('prompt')}</div>
              {role.vesume_prompt || t('generic_prompt').replace('{role}', role.name)}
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
          {!roleId && <p className="muted small">{t('pick_role_first')}</p>}
          <button className="btn primary block" disabled={!roleId} onClick={() => setStep('record')}>{t('next')} {t('arrow')}</button>
          <button className="link" disabled={!roleId} onClick={() => { setScript(''); setStep('record'); }}>{tr('record_no_script')}</button>
        </>
      )}
      {step === 'record' && (
        <Recorder mode="vesume" script={script} minSeconds={MIN_S} maxSeconds={MAX_S} progress={progress} onAccept={onAccept} onClose={() => setStep('script')} />
      )}
      {step === 'review' && video && (
        <>
          <h2>{role?.name}</h2>
          <VideoPlayer videoId={video.id} src={takeUrl || video.play_url} poster={video.thumb_url} vtt={video.captions_vtt} stamp={video.created} className="tall" />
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
              {t('publish')}
            </button>
          </div>
          {error && <p className="error">{error}</p>}
        </>
      )}
    </div>
  );
}
