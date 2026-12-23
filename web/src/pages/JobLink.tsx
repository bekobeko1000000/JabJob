import { BadgeCheck, Flame, Sparkle, Users, Video as VideoIcon } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { api, ApiError, cvInvite, serverUrl, linkSource, track, type Job, type Video } from '../api';
import { useAuth } from '../auth';
import { useI18n, tr } from '../i18n';
import { htmlToText } from '../text';
import ReportButton from '../components/ReportButton';
import JobFacts from '../components/JobFacts';
import { payText } from '../components/JobItem';
import { ago, Avatar, PageSkeleton } from '../components/ui';
import VideoPlayer from '../components/VideoPlayer';

// Screen C1: opened from WhatsApp, TikTok, Instagram or a QR code.
export default function JobLink() {
  const { token } = useParams();
  const { me, refresh } = useAuth();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [job, setJob] = useState<Job | null>(null);
  const [params] = useSearchParams();
  const [vesumes, setVesumes] = useState<Video[] | null>(null);
  const [error, setError] = useState('');
  const [justApplied, setDone] = useState(false);

  useEffect(() => {
    const inv = cvInvite(token || '');
    api<{ job: Job }>(`/public/jobs/${token}` + (inv ? `?inv=${encodeURIComponent(inv)}` : '')).then((o) => setJob(o.job)).catch(() => setError(tr('bad_job_link')));
    if (token) track('job_link_view', { job_token: token, source: linkSource() });
  }, [token]);
  useEffect(() => {
    if (me?.role === 'candidate')
      api<{ videos: Video[] }>('/candidate/videos').then((o) =>
        setVesumes(o.videos.filter((v) => v.kind === 'vesume' && v.state === 'published')),
      );
  }, [me]);

  const record = `/me/vesume/new?role=${job?.role?.id || ''}&job=${token}`;
  // Tapped "Apply" before signing in or switching sides (?go=1): carry on, without a second tap
  const carryOn = params.has('go') && me?.role === 'candidate' && !!job?.open && !job.screening && !job.applied && vesumes?.length === 0;
  useEffect(() => {
    if (carryOn) nav(record, { replace: true });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [carryOn]);

  if (error) return <div className="card narrow error">{error}</div>;
  if (!job || carryOn) return <PageSkeleton />;
  // Screening link: the questions come right after the Vesume. Someone who stopped halfway goes on from there.
  const pending = me?.role === 'candidate' ? job.answer_application : null;
  const done = !pending && !job.ask_questions && (justApplied || (!!job.applied && me?.role === 'candidate'));

  const forRole = vesumes?.find((v) => v.role?.id === job.role?.id) || vesumes?.[0];
  const apply = async () => {
    try {
      await api('/candidate/apply', { share_token: token, vesume_id: forRole?.id, cv_invite: cvInvite(token || '') });
      setDone(true);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : tr('could_not_apply'));
    }
  };
  const here = `/j/${token}?go=1`;
  const about = htmlToText(job.description);

  const company = (
    <>
      <Avatar name={job.employer || '?'} src={serverUrl(job.employer_photo || null)} size={48} />
      <span className="row-main">
        <span className="row-title">{job.employer || t('confidential_company')} {job.employer_verified && <BadgeCheck size={15} className="verified" />}</span>
        <span className="row-sub">{[job.category?.name, job.posted && ago(job.posted, lang)].filter(Boolean).join(' · ')}</span>
      </span>
    </>
  );
  return (
    <div className="card narrow job-link">
      {job.employer_slug ? <Link className="job-hero" to={`/c/${job.employer_slug}`}>{company}</Link> : <div className="job-hero">{company}</div>}
      <h2>{job.headcount > 1 ? `${job.headcount} × ` : ''}{job.title}</h2>
      {payText(job) && <div className="job-pay">{payText(job)}</div>}
      {(job.label || job.applicants !== undefined) && (
        <div className="row wrap gap-s">
          {job.label === 'first' && <span className="tag info"><Sparkle size={12} /> {t('be_the_first')}</span>}
          {job.label === 'few' && <span className="tag warn"><Flame size={12} /> {t('few_applicants')}</span>}
          {!!job.applicants && <span className="muted small"><Users size={13} className="ico" /> {t('n_applicants').replace('{n}', String(job.applicants))}</span>}
        </div>
      )}
      {job.job_video && (
        <VideoPlayer src={job.job_video.play_url} poster={job.job_video.thumb_url} vtt={job.job_video.captions_vtt} className="job-video" />
      )}
      <div className="card job-block"><JobFacts job={job} /></div>
      {about && <section><h4>{t('about_job')}</h4><p className="job-desc" dir="auto">{about}</p></section>}
      {job.requirements && job.requirements.length > 0 && (
        <section><h4>{t('requirements')}</h4><ul className="ticks">{job.requirements.map((r) => <li key={r}>{r}</li>)}</ul></section>
      )}
      {job.skills.length > 0 && (
        <section><h4>{t('skills')}</h4><div className="chips">{job.skills.map((s) => <span key={s.id} className="chip soft">{s.name}</span>)}</div></section>
      )}
      {job.benefits && job.benefits.length > 0 && (
        <section><h4>{t('benefits')}</h4><div className="chips">{job.benefits.map((b) => <span key={b} className="chip soft">{b}</span>)}</div></section>
      )}
      {job.vesume_prompt && (
        <div className="prompt-box job-block">
          <div className="muted small">{tr('what_to_say')}</div>
          {job.vesume_prompt}
        </div>
      )}
      {job.screening && job.open && !done && (
        <div className="card soft-card job-block">
          <strong>{t('screen_steps_title')}</strong>
          <ol className="small">
            {!job.ask_questions && <li>{t('screen_step_vesume')}</li>}
            <li>{t('screen_step_questions').replace('{n}', String(job.question_count || 0))}</li>
            <li>{t('screen_step_send')}</li>
          </ol>
          <p className="small muted">{t('screen_steps_note')}</p>
        </div>
      )}
      <div className={'apply-bar' + (job.open && !done ? '' : ' done')}>
      {!job.open && <p className="error">{tr('job_closed')}</p>}
      {job.open && done && (
        <p className="success">
          ✓ {t('applied')}. <Link to="/me/applications">{t('my_applications')}</Link>
        </p>
      )}
      {job.screening && job.open && !done && !pending && (
        // Signs in or switches sides on the way if needed, then the camera opens with the first question
        <button className="btn primary block big" onClick={() => nav(`/j/${token}/interview`)}>
          <VideoIcon size={15} className="ico" /> {t('screen_start')}
        </button>
      )}
      {!job.screening && job.open && !done && !me && (
        <button className="btn primary block big" onClick={() => nav(`/login?as=candidate&next=${encodeURIComponent(here)}`)}>
          <VideoIcon size={15} className="ico" /> {t('apply_with_video')}
        </button>
      )}
      {!job.screening && job.open && !done && me?.role === 'employer' && (
        // Signed in as an employer (e.g. testing a job with one phone): apply as a candidate.
        <button className="btn primary block big" onClick={async () => {
          if (!me.other_role_ready) return nav(`/switch?to=candidate&next=${encodeURIComponent(here)}`);
          await api('/auth/role', { role: 'candidate' });
          await refresh();
          nav(here, { replace: true });
        }}>
          <VideoIcon size={15} className="ico" /> {t('apply_with_video')}
        </button>
      )}
      {pending && (
        <button className="btn primary block big" onClick={() => nav(`/me/applications/${pending}/answer`)}>
          <VideoIcon size={15} className="ico" /> {t('screen_continue')}
        </button>
      )}
      {!job.screening && job.open && !done && !pending && me?.role === 'candidate' && (
        forRole ? (
          <>
            <button className="btn primary block big" onClick={apply}>{t('apply_with_video')}</button>
            <Link className="link" to={record}>{tr('record_for_job')}</Link>
          </>
        ) : (
          <button className="btn primary block big" onClick={() => { track('apply_start', { job_token: token }); nav(record); }}>
            <VideoIcon size={15} className="ico" /> {t('record_vesume')}
          </button>
        )
      )}
      </div>
      {me?.role === 'employer' && <p className="muted">{tr('signed_in_employer')}</p>}
      {token && <ReportButton jobToken={token} />}
    </div>
  );
}
