import { useEffect, useRef, useState } from 'react';
import { Navigate, useNavigate, useParams } from 'react-router-dom';
import { api, cvInvite, track, uploadVideo, type Application, type Job, type UploadInstructions, type Video } from '../../api';
import Recorder, { type Take } from '../../components/Recorder';
import { PageSkeleton } from '../../components/ui';
import { tr, useI18n } from '../../i18n';

/** The screening link's interview: the camera opens with the question on top. The first question asks
 *  them to introduce themselves (this becomes their Vesume), then ReplyQuestions asks the job's own. */
export default function ScreeningInterview() {
  const { token = '' } = useParams();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [job, setJob] = useState<Job | null>(null);
  const [take, setTake] = useState<{ take: Take; count: number } | null>(null);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState('');
  const saved = useRef<{ id: number; uploaded?: boolean } | null>(null); // so that "try again" does not upload twice

  const apply = async (vesumeId?: number) => {
    const out = await api<{ application: Application }>('/candidate/apply', { share_token: token, vesume_id: vesumeId, cv_invite: cvInvite(token) });
    nav(`/me/applications/${out.application.id}/answer`, { replace: true });
  };
  useEffect(() => {
    api<{ job: Job }>(`/public/jobs/${token}`).then(async (o) => {
      // Applied before through the normal link: they have a Vesume there, only the questions are left
      if (o.job.ask_questions) await apply();
      else setJob(o.job);
    }).catch((e) => setError(e.message));
    track('apply_start', { job_token: token });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const send = async (it: { take: Take; count: number }) => {
    setTake(it);
    setError('');
    try {
      if (!saved.current) {
        const created = await api<{ video: Video; upload: UploadInstructions }>('/candidate/videos', {
          kind: 'vesume', job_token: token, language_code: lang, mime_type: it.take.mimeType,
        });
        await uploadVideo(created.upload, it.take.blob, setProgress);
        saved.current = { id: created.video.id };
      }
      const { id } = saved.current;
      if (!saved.current.uploaded) {
        await api(`/candidate/videos/${id}/complete`, { duration: it.take.duration, take_count: it.count });
        saved.current.uploaded = true;
      }
      await api(`/candidate/videos/${id}/publish`, {});
      await apply(id);
    } catch (e: any) {
      setError(e.message);
    }
  };

  if (error)
    return (
      <div className="card narrow">
        <p className="error">{error}</p>
        {take && <button className="btn primary block" onClick={() => send(take)}>{t('try_again')}</button>}
      </div>
    );
  if (!job) return <PageSkeleton />;
  if (job.answer_application) return <Navigate to={`/me/applications/${job.answer_application}/answer`} replace />;
  if (!job.screening || !job.open || job.applied) return <Navigate to={`/j/${token}`} replace />;
  if (take)
    return (
      <div className="center">
        <p>{progress < 100 ? `${t('uploading')} ${progress}%` : `${t('checking')}…`}</p>
        <div className="progress"><div style={{ width: `${progress}%` }} /></div>
      </div>
    );
  return (
    <Recorder mode="reply" question={job.vesume_prompt || tr('screen_intro')} minSeconds={30} maxSeconds={60} thinkSeconds={30}
      label={t('question_n_of').replace('{n}', '1').replace('{total}', String((job.question_count || 0) + 1)) + ' · ' + job.title}
      onAccept={(x, count) => send({ take: x, count })} onClose={() => nav(`/j/${token}`, { replace: true })} />
  );
}
