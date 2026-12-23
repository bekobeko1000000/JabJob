import { useEffect, useState } from 'react';
import { Navigate, useNavigate, useParams } from 'react-router-dom';
import { api, canAnswer, uploadVideo, type Application, type UploadInstructions, type Video } from '../../api';
import InterviewSent from '../../components/InterviewSent';
import Recorder, { type Take } from '../../components/Recorder';
import JobLine from '../../components/JobLine';
import StepBar from '../../components/StepBar';
import VideoPlayer from '../../components/VideoPlayer';
import { useI18n } from '../../i18n';
import { PageSkeleton } from '../../components/ui';

// Screen C7: video reply mode. Each employer question is shown on screen;
// retakes are allowed before sending.
export default function ReplyQuestions() {
  const { id } = useParams();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [app, setApp] = useState<Application | null>(null);
  const [index, setIndex] = useState(0);
  const [recording, setRecording] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState('');
  const [sent, setSent] = useState(false);

  const load = async () => {
    const out = await api<{ application: Application }>(`/candidate/applications/${id}`);
    setApp(out.application);
    return out.application;
  };
  useEffect(() => {
    load().then((a) => {
      const first = a.questions.findIndex((q) => !q.answer);
      setIndex(first >= 0 ? first : 0);
      setRecording(first >= 0);
    }).catch((e) => setError(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  if (!app) return error ? <div className="card narrow error">{error}</div> : <PageSkeleton />;
  if (sent) return <InterviewSent title={app.job.title} employer={app.job.employer} />;
  // Sent already, too late, or the employer moved on: the application page says where things stand
  if (!canAnswer(app) || !app.questions.length) return <Navigate to={`/me/applications/${app.id}`} replace />;
  const q = app.questions[Math.min(index, app.questions.length - 1)];
  // The last step is always "check and send"
  const total = app.questions.length + 1;
  const allAnswered = app.questions.every((x) => x.answer);

  const onAccept = async (take: Take, takeCount: number) => {
    setProgress(0);
    const created = await api<{ video: Video; upload: UploadInstructions }>('/candidate/videos', {
      kind: 'reply', applicant_id: app.id, question_id: q.id, language_code: lang, mime_type: take.mimeType,
    });
    await uploadVideo(created.upload, take.blob, setProgress);
    await api(`/candidate/videos/${created.video.id}/complete`, { duration: take.duration, take_count: takeCount });
    const fresh = await load();
    const nextIdx = fresh.questions.findIndex((x) => !x.answer);
    if (nextIdx >= 0) setIndex(nextIdx);
    setRecording(nextIdx >= 0);
  };

  const submit = async () => {
    setError('');
    try {
      await api(`/candidate/applications/${app.id}/submit`, {});
      setSent(true);
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <div className="page narrow-page">
      <StepBar n={allAnswered ? total : index + 1} total={total} />
      <h1 className="page-title">{allAnswered ? t('check_and_send') : app.job.title}</h1>
      <JobLine title={app.job.title} employer={app.job.employer} />
      {app.screening_open && <p className="muted small">{t('screen_unfinished')}</p>}
      <div className="steps">
        {app.questions.map((x, i) => (
          <button key={x.id} className={'step' + (i === index ? ' on' : '') + (x.answer ? ' done' : '')}
            onClick={() => { setIndex(i); setRecording(!x.answer); }}>
            {x.answer ? '✓' : i + 1}
          </button>
        ))}
      </div>
      <div className="muted small">{t('question')} {index + 1} {t('of')} {app.questions.length}</div>
      <p className="question-text">{q.text}</p>
      {recording ? (
        <Recorder key={q.id} mode="reply" question={q.text} maxSeconds={q.max_seconds || 90} onAccept={onAccept}
          step={{ n: index + 1, total }} progress={progress} job={app.job.title}
          label={t('question_from').replace('{employer}', app.job.employer || t('the_employer'))}
          onClose={() => (q.answer ? setRecording(false) : nav(`/me/applications/${app.id}`))} />
      ) : q.answer ? (
        <>
          <VideoPlayer videoId={q.answer.id} src={q.answer.play_url} poster={q.answer.thumb_url} vtt={q.answer.captions_vtt} stamp={q.answer.created} className="tall" />
          {q.answer.feedback && <p className="small"><b>{t('feedback_private')}:</b> {q.answer.feedback}</p>}
          <button className="btn ghost" onClick={() => setRecording(true)}>↺ {t('retake')}</button>
        </>
      ) : null}
      {error && <p className="error">{error}</p>}
      {allAnswered && !recording && (
        <div className="apply-bar"><button className="btn primary block big" onClick={submit}>{t('send_answers')} {t('arrow')}</button></div>
      )}
    </div>
  );
}
