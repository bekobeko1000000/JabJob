import { BadgeCheck, Flame, Sparkle, Users, Video as VideoIcon } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, ApiError, cvInvite, serverUrl, linkSource, track, type Job } from '../api';
import { useAuth } from '../auth';
import { useI18n, tr } from '../i18n';
import { htmlToText } from '../text';
import ReportButton from '../components/ReportButton';
import JobFacts from '../components/JobFacts';
import { payText } from '../components/JobItem';
import OpenInApp from '../components/OpenInApp';
import { ago, Avatar, PageSkeleton } from '../components/ui';
import VideoPlayer from '../components/VideoPlayer';

// Screen C1: opened from WhatsApp, TikTok, Instagram or a QR code.
export default function JobLink() {
  const { token } = useParams();
  const { me } = useAuth();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    const inv = cvInvite(token || '');
    api<{ job: Job }>(`/public/jobs/${token}` + (inv ? `?inv=${encodeURIComponent(inv)}` : '')).then((o) => setJob(o.job))
      .catch((e) => setError(e instanceof ApiError && e.status === 404 ? tr('bad_job_link') : e.message || tr('try_again')));
    if (token) track('job_link_view', { job_token: token, source: linkSource() });
  }, [token]);
  if (error) return <div className="card narrow error">{error}</div>;
  if (!job) return <PageSkeleton />;
  // Every link leads to the same guided flow. Someone who stopped halfway goes on from there.
  const pending = me?.role === 'candidate' ? job.answer_application : null;
  const applied = me?.role === 'candidate' && !!job.applied;
  const done = applied && !pending && !job.ask_questions;
  const n = job.question_count || 0;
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
      <OpenInApp />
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
        <VideoPlayer videoId={job.job_video.id} src={job.job_video.play_url} poster={job.job_video.thumb_url} vtt={job.job_video.captions_vtt} className="job-video" />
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
      {!n && job.vesume_prompt && (
        <div className="prompt-box job-block">
          <div className="muted small">{tr('what_to_say')}</div>
          {job.vesume_prompt}
        </div>
      )}
      {n > 0 && job.open && !done && (
        <div className="card soft-card job-block">
          <strong>{t('screen_steps_title')}</strong>
          <ol className="small">
            {me?.role !== 'candidate' && <li>{t('screen_step_code')}</li>}
            <li>{t('screen_step_questions').replace('{n}', String(n))}</li>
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
      {job.open && !done && (
        // Signs in or switches sides on the way if needed, then the camera opens
        <button className="btn primary block big" onClick={() => nav(pending ? `/me/applications/${pending}/answer` : `/j/${token}/interview`)}>
          <VideoIcon size={15} className="ico" /> {t(pending || job.ask_questions ? 'screen_continue' : n ? 'screen_start' : 'apply_with_video')}
        </button>
      )}
      </div>
      {me?.role === 'employer' && <p className="muted">{tr('signed_in_employer')}</p>}
      {token && <ReportButton jobToken={token} />}
    </div>
  );
}
