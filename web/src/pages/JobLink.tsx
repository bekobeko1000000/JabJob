import { Banknote, Clock, Languages, MapPin, Video as VideoIcon } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, ApiError, linkSource, track, type Job, type Video } from '../api';
import { useAuth } from '../auth';
import { label, useI18n, tr } from '../i18n';
import ReportButton from '../components/ReportButton';
import { PageSkeleton } from '../components/ui';

// Screen C1: opened from WhatsApp, TikTok, Instagram or a QR code.
export default function JobLink() {
  const { token } = useParams();
  const { me, refresh } = useAuth();
  const { t } = useI18n();
  const nav = useNavigate();
  const [job, setJob] = useState<Job | null>(null);
  const [vesumes, setVesumes] = useState<Video[]>([]);
  const [error, setError] = useState('');
  const [justApplied, setDone] = useState(false);

  useEffect(() => {
    api<{ job: Job }>(`/public/jobs/${token}`).then((o) => setJob(o.job)).catch(() => setError(tr('bad_job_link')));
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
  const done = justApplied || (!!job.applied && me?.role === 'candidate');

  const forRole = vesumes.find((v) => v.role?.id === job.role?.id) || vesumes[0];
  const apply = async () => {
    try {
      await api('/candidate/apply', { share_token: token, vesume_id: forRole?.id });
      setDone(true);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : tr('could_not_apply'));
    }
  };
  const here = `/j/${token}`;

  return (
    <div className="card narrow job-link">
      <div className="muted small">{job.employer}</div>
      <h2>{job.headcount > 1 ? `${job.headcount} × ` : ''}{job.title}</h2>
      <div className="facts">
        {job.area && <span><MapPin size={15} className="ico" /> {job.area.name}</span>}
        {job.availability && <span><Clock size={15} className="ico" /> {label(job.availability)}</span>}
        {job.pay && (job.pay.min || job.pay.max) ? (
          <span><Banknote size={15} className="ico" /> {job.pay.min ? job.pay.min.toLocaleString() : ''}{job.pay.max ? `–${job.pay.max.toLocaleString()}` : ''} {job.pay.currency} {label(job.pay.period)}</span>
        ) : null}
        {job.languages.map((l) => <span key={l.code}><Languages size={15} className="ico" /> {l.name} ({label(l.min_level)})</span>)}
      </div>
      {job.vesume_prompt && (
        <div className="prompt-box">
          <div className="muted small">{tr('what_to_say')}</div>
          {job.vesume_prompt}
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
          <VideoIcon size={15} className="ico" /> {t('apply_with_video')}
        </button>
      )}
      {job.open && !done && me?.role === 'employer' && (
        // Signed in as an employer (e.g. testing a job with one phone): apply as a candidate.
        <button className="btn primary block big" onClick={async () => {
          if (!me.other_role_ready) return nav(`/switch?to=candidate&next=${encodeURIComponent(here)}`);
          await api('/auth/role', { role: 'candidate' });
          await refresh();
        }}>
          <VideoIcon size={15} className="ico" /> {t('apply_with_video')}
        </button>
      )}
      {job.open && !done && me?.role === 'candidate' && (
        forRole ? (
          <>
            <p className="muted small">You will apply with your Vesume: {forRole.role?.name}</p>
            <button className="btn primary block big" onClick={apply}>{t('apply_with_video')}</button>
            <Link className="link" to={`/me/vesume/new?role=${job.role?.id || ''}&job=${token}`}>{tr('record_for_job')}</Link>
          </>
        ) : (
          <button className="btn primary block big" onClick={() => { track('apply_start', { job_token: token }); nav(`/me/vesume/new?role=${job.role?.id || ''}&job=${token}`); }}>
            <VideoIcon size={15} className="ico" /> {t('record_vesume')}
          </button>
        )
      )}
      {me?.role === 'employer' && <p className="muted">{tr('signed_in_employer')}</p>}
      {token && <ReportButton jobToken={token} />}
    </div>
  );
}
