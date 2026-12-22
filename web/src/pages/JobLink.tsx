import { Banknote, Briefcase, Building, CalendarX, Clock, Flame, GraduationCap, Gift, Languages, MapPin, Sparkle, Users, Video as VideoIcon } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, ApiError, cvInvite, linkSource, track, type Job, type Video } from '../api';
import { useAuth } from '../auth';
import { label, useI18n, tr } from '../i18n';
import { htmlToText } from '../text';
import ReportButton from '../components/ReportButton';
import { ago, PageSkeleton } from '../components/ui';
import VideoPlayer from '../components/VideoPlayer';

// Screen C1: opened from WhatsApp, TikTok, Instagram or a QR code.
export default function JobLink() {
  const { token } = useParams();
  const { me, refresh } = useAuth();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [job, setJob] = useState<Job | null>(null);
  const [vesumes, setVesumes] = useState<Video[]>([]);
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

  if (error) return <div className="card narrow error">{error}</div>;
  if (!job) return <PageSkeleton />;
  // Screening link: the questions come right after the Vesume. Someone who stopped halfway goes on from there.
  const pending = me?.role === 'candidate' ? job.answer_application : null;
  const done = !pending && (justApplied || (!!job.applied && me?.role === 'candidate'));

  const forRole = vesumes.find((v) => v.role?.id === job.role?.id) || vesumes[0];
  const apply = async () => {
    try {
      await api('/candidate/apply', { share_token: token, vesume_id: forRole?.id, cv_invite: cvInvite(token || '') });
      setDone(true);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : tr('could_not_apply'));
    }
  };
  const here = `/j/${token}`;
  const about = htmlToText(job.description);
  const startLabel = job.screening ? t('screen_start') : t('apply_with_video');
  const record = `/me/vesume/new?role=${job.role?.id || ''}&job=${token}`;

  return (
    <div className="card narrow job-link">
      <div className="muted small">
        {job.employer_slug ? <Link to={`/c/${job.employer_slug}`}>{job.employer}</Link> : job.employer || t('confidential_company')}
        {job.posted && <> · {ago(job.posted, lang)}</>}
      </div>
      <h2>{job.headcount > 1 ? `${job.headcount} × ` : ''}{job.title}</h2>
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
      <div className="facts">
        {job.area && <span><MapPin size={15} className="ico" /> {job.area.name}</span>}
        {job.workplace && <span><Building size={15} className="ico" /> {label('wp_' + job.workplace)}</span>}
        {job.availability && <span><Clock size={15} className="ico" /> {label(job.availability)}</span>}
        {job.pay && (job.pay.min || job.pay.max) ? (
          <span><Banknote size={15} className="ico" /> {job.pay.min ? job.pay.min.toLocaleString() : ''}{job.pay.max ? `–${job.pay.max.toLocaleString()}` : ''} {job.pay.currency} {label(job.pay.period)}</span>
        ) : null}
        {job.career_level && <span><Briefcase size={15} className="ico" /> {label('cl_' + job.career_level)}</span>}
        {(job.years_min || job.years_max) ? <span><Briefcase size={15} className="ico" /> {t('years_range').replace('{min}', String(job.years_min || 0)).replace('{max}', job.years_max ? String(job.years_max) : '+')}</span> : null}
        {job.education_level && job.education_level !== 'none' && <span><GraduationCap size={15} className="ico" /> {label('edu_' + job.education_level)}</span>}
        {job.languages.map((l) => <span key={l.code}><Languages size={15} className="ico" /> {l.name} ({label(l.min_level)})</span>)}
        {job.close_date && <span><CalendarX size={15} className="ico" /> {t('apply_by')} {job.close_date}</span>}
      </div>
      {job.category && <div className="muted small">{job.category.name}{job.role ? ' · ' + job.role.name : ''}</div>}
      {about && <section><h4>{t('about_job')}</h4><p className="job-desc" dir="auto">{about}</p></section>}
      {job.requirements && job.requirements.length > 0 && (
        <section><h4>{t('requirements')}</h4><ul className="ticks">{job.requirements.map((r) => <li key={r}>{r}</li>)}</ul></section>
      )}
      {job.skills.length > 0 && (
        <div className="chips">{job.skills.map((s) => <span key={s.id} className="chip">{s.name}</span>)}</div>
      )}
      {job.benefits && job.benefits.length > 0 && (
        <section><h4><Gift size={15} className="ico" /> {t('benefits')}</h4><div className="chips">{job.benefits.map((b) => <span key={b} className="chip soft">{b}</span>)}</div></section>
      )}
      {job.vesume_prompt && (
        <div className="prompt-box">
          <div className="muted small">{tr('what_to_say')}</div>
          {job.vesume_prompt}
        </div>
      )}
      {job.screening && job.open && !done && (
        <div className="card soft-card">
          <strong>{t('screen_steps_title')}</strong>
          <ol className="small">
            <li>{t('screen_step_vesume')}</li>
            <li>{t('screen_step_questions').replace('{n}', String(job.question_count || 0))}</li>
          </ol>
          <p className="small muted">{t('screen_steps_note')}</p>
        </div>
      )}
      {!job.open && <p className="error">{tr('job_closed')}</p>}
      {job.open && done && (
        <p className="success">
          ✓ {t('applied')}. <Link to="/me/applications">{t('my_applications')}</Link>
        </p>
      )}
      {job.open && !done && !me && (
        <button className="btn primary block big" onClick={() => nav(`/login?as=candidate&next=${encodeURIComponent(here)}`)}>
          <VideoIcon size={15} className="ico" /> {startLabel}
        </button>
      )}
      {job.open && !done && me?.role === 'employer' && (
        // Signed in as an employer (e.g. testing a job with one phone): apply as a candidate.
        <button className="btn primary block big" onClick={async () => {
          if (!me.other_role_ready) return nav(`/switch?to=candidate&next=${encodeURIComponent(here)}`);
          await api('/auth/role', { role: 'candidate' });
          await refresh();
        }}>
          <VideoIcon size={15} className="ico" /> {startLabel}
        </button>
      )}
      {pending && (
        <button className="btn primary block big" onClick={() => nav(`/me/applications/${pending}/answer`)}>
          <VideoIcon size={15} className="ico" /> {t('screen_continue')}
        </button>
      )}
      {job.open && !done && !pending && me?.role === 'candidate' && (
        // A screening link always asks for a new Vesume about this job
        forRole && !job.screening ? (
          <>
            <p className="muted small">{t('apply_with_vesume')}: {forRole.role?.name}</p>
            <button className="btn primary block big" onClick={apply}>{t('apply_with_video')}</button>
            <Link className="link" to={record}>{tr('record_for_job')}</Link>
          </>
        ) : (
          <button className="btn primary block big" onClick={() => { track('apply_start', { job_token: token }); nav(record); }}>
            <VideoIcon size={15} className="ico" /> {job.screening ? startLabel : t('record_vesume')}
          </button>
        )
      )}
      {me?.role === 'employer' && <p className="muted">{tr('signed_in_employer')}</p>}
      {token && <ReportButton jobToken={token} />}
    </div>
  );
}
