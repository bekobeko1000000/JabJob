import { useEffect, useState } from 'react';
import { Navigate, useNavigate, useParams } from 'react-router-dom';
import { api, canAnswer, uploadVideo, type Application, type UploadInstructions, type Video } from '../../api';
import Recorder, { type Take } from '../../components/Recorder';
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
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState('');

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
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  if (!app) return <PageSkeleton />;
  // Sent already, too late, or the employer moved on: the application page says where things stand
  if (!canAnswer(app) || !app.questions.length) return <Navigate to={`/me/applications/${app.id}`} replace />;
  const q = app.questions[Math.min(index, app.questions.length - 1)];
  // Screening link: "introduce yourself" was question 1
  const intro = app.screening_open ? 1 : 0;
  const total = app.questions.length + intro;
  const allAnswered = app.questions.every((x) => x.answer);

  const onAccept = async (take: Take, takeCount: number) => {
    setError('');
    setProgress(0);
    try {
      const created = await api<{ video: Video; upload: UploadInstructions }>('/candidate/videos', {
        kind: 'reply', applicant_id: app.id, question_id: q.id, language_code: lang, mime_type: take.mimeType,
      });
      await uploadVideo(created.upload, take.blob, setProgress);
      await api(`/candidate/videos/${created.video.id}/complete`, { duration: take.duration, take_count: takeCount });
      const fresh = await load();
      setProgress(null);
      const nextIdx = fresh.questions.findIndex((x) => !x.answer);
      if (nextIdx >= 0) {
        setIndex(nextIdx);
        setRecording(true);
      } else setRecording(false);
    } catch (e: any) {
      setError(e.message);
      setProgress(null);
    }
  };

  const submit = async () => {
    try {
      await api(`/candidate/applications/${app.id}/submit`, {});
      nav('/me/applications');
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <div className="page narrow-page">
      <span className="studio-kicker">{t('question')} · {total}</span>
      <h1 className="page-title">{app.job.title}</h1>
      {app.screening_open && <p className="muted small">{t('screen_unfinished')}</p>}
      <div className="steps">
        {!!intro && <span className="step done" style={{ display: 'grid', placeItems: 'center' }}>✓</span>}
        {app.questions.map((x, i) => (
          <button key={x.id} className={'step' + (i === index ? ' on' : '') + (x.answer ? ' done' : '')}
            onClick={() => { setIndex(i); setRecording(!x.answer); }}>
            {x.answer ? '✓' : i + 1 + intro}
          </button>
        ))}
      </div>
      <div className="muted small">{t('question')} {index + 1 + intro} {t('of')} {total}</div>
      <p className="question-text">{q.text}</p>
      {progress !== null ? (
        <div className="center">
          <p>{t('uploading')} {progress}%</p>
          <div className="progress"><div style={{ width: `${progress}%` }} /></div>
        </div>
      ) : recording ? (
        <Recorder key={q.id} mode="reply" question={q.text} maxSeconds={q.max_seconds || 90} onAccept={onAccept}
          label={t('question_n_of').replace('{n}', String(index + 1 + intro)).replace('{total}', String(total)) + ' · ' + app.job.title}
          onClose={() => (q.answer ? setRecording(false) : nav(`/me/applications/${app.id}`))} />
      ) : q.answer ? (
        <>
          <VideoPlayer src={q.answer.play_url} poster={q.answer.thumb_url} vtt={q.answer.captions_vtt} stamp={q.answer.created} className="tall" />
          {q.answer.feedback && <p className="small"><b>{t('feedback_private')}:</b> {q.answer.feedback}</p>}
          <button className="btn ghost" onClick={() => setRecording(true)}>↺ {t('retake')}</button>
        </>
      ) : null}
      {error && <p className="error">{error}</p>}
      {allAnswered && !recording && progress === null && (
        <button className="btn primary block big" onClick={submit}>{t('send_answers')} →</button>
      )}
    </div>
  );
}
