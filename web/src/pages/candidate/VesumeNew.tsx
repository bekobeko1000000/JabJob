import { Sparkles } from 'lucide-react';
import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api, uploadVideo, type UploadInstructions, type Video } from '../../api';
import { useAuth } from '../../auth';
import { Chips } from '../../components/Chips';
import HintBox from '../../components/HintBox';
import Recorder, { type Take } from '../../components/Recorder';
import VideoPlayer from '../../components/VideoPlayer';
import { useI18n, tr } from '../../i18n';
import { PageSkeleton } from '../../components/ui';

// Screens C4 (script), C4b (record with teleprompter) and C5 (review and publish).
export default function VesumeNew() {
  const { catalog } = useAuth();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [params] = useSearchParams();
  const jobToken = params.get('job');
  const [roleId, setRoleId] = useState<number | null>(Number(params.get('role')) || null);
  const [script, setScript] = useState('');
  const [spoken, setSpoken] = useState(lang === 'ar' ? 'ar' : 'en');
  const [step, setStep] = useState<'script' | 'record' | 'upload' | 'review'>('script');
  const [progress, setProgress] = useState(0);
  const [video, setVideo] = useState<Video | null>(null);
  const [accept, setAccept] = useState<number[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  if (!catalog) return <PageSkeleton />;
  const role = catalog.roles.find((r) => r.id === roleId);

  const tidy = async () => {
    setBusy(true);
    try {
      const out = await api<{ script: string }>('/candidate/script/tidy', { script, role_id: roleId });
      setScript(out.script);
    } finally {
      setBusy(false);
    }
  };

  const onAccept = async (take: Take, takeCount: number) => {
    setStep('upload');
    setError('');
    try {
      const created = await api<{ video: Video; upload: UploadInstructions }>('/candidate/videos', {
        kind: 'vesume', role_id: roleId, script, language_code: spoken, mime_type: take.mimeType,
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
        await api('/candidate/apply', { share_token: jobToken, vesume_id: video.id });
        nav('/me/applications');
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
          {!jobToken && (
            <section>
              <h4>{t('pick_role')}</h4>
              <Chips multiple={false} options={catalog.roles} value={roleId ? [roleId] : []} onChange={(v) => setRoleId((v[0] as number) || null)} />
            </section>
          )}
          {role?.vesume_prompt && (
            <div className="prompt-box">
              <div className="muted small">{tr('prompt')}</div>
              {role.vesume_prompt}
            </div>
          )}
          <p className="muted small">{t('script_help')}</p>
          <textarea
            rows={8}
            value={script}
            onChange={(e) => setScript(e.target.value)}
            placeholder={tr('script_placeholder')}
            dir="auto"
          />
          <div className="row between">
            <span className="muted small">{script.split(/\s+/).filter(Boolean).length} words · about {Math.round((script.split(/\s+/).filter(Boolean).length / 140) * 60)}s</span>
            <button className="btn ghost" disabled={!script.trim() || busy} onClick={tidy}><Sparkles size={15} className="ico" /> {t('tidy')}</button>
          </div>
          <label>
            Spoken language
            <select value={spoken} onChange={(e) => setSpoken(e.target.value)}>
              {catalog.languages.map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}
            </select>
          </label>
          <button className="btn primary block" disabled={!roleId} onClick={() => setStep('record')}>{t('next')} →</button>
          <button className="link" disabled={!roleId} onClick={() => { setScript(''); setStep('record'); }}>{tr('record_no_script')}</button>
        </>
      )}
      {step === 'record' && (
        <>
          <Recorder mode="vesume" script={script} minSeconds={30} maxSeconds={60} onAccept={onAccept} onClose={() => setStep('script')} />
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
          <VideoPlayer src={video.play_url} poster={video.thumb_url} vtt={video.captions_vtt} className="tall" />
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
              {jobToken ? `${t('publish')} + ${t('apply_with_video')}` : t('publish')}
            </button>
          </div>
          {error && <p className="error">{error}</p>}
        </>
      )}
    </div>
  );
}
