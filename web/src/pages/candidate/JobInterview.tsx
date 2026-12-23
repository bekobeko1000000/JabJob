import { useEffect, useRef, useState } from 'react';
import { Navigate, useNavigate, useParams } from 'react-router-dom';
import { api, cvInvite, track, uploadVideo, type Application, type Job, type UploadInstructions, type Video } from '../../api';
import InterviewSent from '../../components/InterviewSent';
import JobLine from '../../components/JobLine';
import Recorder, { type Take } from '../../components/Recorder';
import { PageSkeleton } from '../../components/ui';
import VideoPlayer from '../../components/VideoPlayer';
import { tr, useI18n } from '../../i18n';

/** The guided flow behind every job link, for signed-in candidates only. The employer's questions come one by
 *  one on camera (ReplyQuestions), and the last step is check and send: no video resume needed.
 *  A job without questions asks for a video resume instead. The job gives the role; nobody has to pick one. */
export default function JobInterview() {
  const { token = '' } = useParams();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [job, setJob] = useState<Job | null>(null);
  const [mine, setMine] = useState<Video | null>(null); // a video resume they already have
  const [recording, setRecording] = useState(false);
  const [progress, setProgress] = useState(0);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');
  // so that "send again" does not upload the same take twice
  const saved = useRef<{ blob: Blob; id: number; uploaded?: boolean } | null>(null);

  const apply = async (vesumeId?: number) => {
    const out = await api<{ application: Application }>('/candidate/apply', {
      share_token: token, vesume_id: vesumeId, interview: true, cv_invite: cvInvite(token),
    });
    if (out.application.screening_open) nav(`/me/applications/${out.application.id}/answer`, { replace: true });
    else setSent(true);
  };
  useEffect(() => {
    (async () => {
      const { job: j } = await api<{ job: Job }>(`/public/jobs/${token}`);
      if (j.open && !j.answer_application && (j.ask_questions || (j.question_count && !j.applied))) return apply();
      if (j.open && !j.applied) {
        const { videos } = await api<{ videos: Video[] }>('/candidate/videos');
        const ready = videos.filter((v) => v.kind === 'vesume' && v.state === 'published');
        setMine(ready.find((v) => j.role && v.role?.id === j.role.id) || ready[0] || null);
      }
      setJob(j);
    })().catch((e) => setError(e.message));
    track('apply_start', { job_token: token });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const onAccept = async (take: Take, count: number) => {
    if (saved.current?.blob !== take.blob) {
      setProgress(0);
      const created = await api<{ video: Video; upload: UploadInstructions }>('/candidate/videos', {
        kind: 'vesume', job_token: token, language_code: lang, mime_type: take.mimeType,
      });
      await uploadVideo(created.upload, take.blob, setProgress);
      saved.current = { blob: take.blob, id: created.video.id };
    }
    const it = saved.current;
    if (!it.uploaded) {
      await api(`/candidate/videos/${it.id}/complete`, { duration: take.duration, take_count: count });
      it.uploaded = true;
    }
    await api(`/candidate/videos/${it.id}/publish`, {});
    await apply(it.id);
  };

  const reuse = async () => {
    setBusy(true);
    setError('');
    try {
      await apply(mine!.id);
    } catch (e: any) {
      setError(e.message);
      setBusy(false);
    }
  };

  if (sent) return <InterviewSent title={job?.title || ''} employer={job?.employer} />;
  if (!job) return error ? <div className="card narrow error">{error}</div> : <PageSkeleton />;
  if (job.answer_application) return <Navigate to={`/me/applications/${job.answer_application}/answer`} replace />;
  if (!job.open || job.applied) return <Navigate to={`/j/${token}`} replace />;

  if (mine && !recording)
    return (
      <div className="page narrow-page">
        <h1 className="page-title">{t('step_vesume')}</h1>
        <JobLine title={job.title} employer={job.employer} />
        <p className="muted">{t('have_vesume')}</p>
        {job.vesume_prompt && <div className="prompt-box"><div className="muted small">{tr('what_to_say')}</div>{job.vesume_prompt}</div>}
        <VideoPlayer videoId={mine.id} src={mine.play_url} poster={mine.thumb_url} vtt={mine.captions_vtt} stamp={mine.created} className="tall" />
        {error && <p className="error">{error}</p>}
        <div className="apply-bar btn-pair">
          <button className="btn block" onClick={() => setRecording(true)}>{t('record_new')}</button>
          <button className="btn primary block" disabled={busy} onClick={reuse}>{t('use_this_vesume')} {t('arrow')}</button>
        </div>
      </div>
    );
  return (
    <Recorder mode="reply" question={job.vesume_prompt || tr('screen_intro')} minSeconds={30} maxSeconds={60} thinkSeconds={30}
      progress={progress} label={t('step_vesume')} job={job.title} onAccept={onAccept}
      onClose={() => (mine ? setRecording(false) : nav(`/j/${token}`, { replace: true }))} />
  );
}
