import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, type Job } from '../../api';
import { useAuth } from '../../auth';
import { useI18n } from '../../i18n';

export default function EmployerJobs() {
  const { me } = useAuth();
  const { t } = useI18n();
  const [jobs, setJobs] = useState<Job[] | null>(null);
  useEffect(() => {
    api<{ jobs: Job[] }>('/employer/jobs').then((o) => setJobs(o.jobs));
  }, []);
  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h2>{t('my_jobs')}</h2>
          <div className="muted small">{me?.company?.name}</div>
        </div>
        <Link className="btn primary" to="/employer/jobs/new">+ {t('new_job')}</Link>
      </div>
      {jobs?.length === 0 && (
        <Link to="/employer/jobs/new" className="banner">Describe your first job in a chat. It takes a minute →</Link>
      )}
      <div className="grid">
        {jobs?.map((j) => (
          <Link key={j.id} to={j.state === 'draft' ? `/employer/jobs/${j.id}/chat` : `/employer/jobs/${j.id}`} className="card job-card">
            <div className="row between">
              <strong>{j.headcount > 1 ? `${j.headcount} × ` : ''}{j.title}</strong>
              <span className={'tag ' + (j.state === 'published' ? 'good' : 'muted')}>{j.state === 'published' ? 'Open' : j.state === 'draft' ? 'Draft' : 'Closed'}</span>
            </div>
            <div className="muted small">{j.area?.name}</div>
            <div className="counts">
              <span>{(j.counts?.sent || 0)} new</span>
              <span>{(j.counts?.shortlisted || 0) + (j.counts?.answer_questions || 0)} shortlisted</span>
              <span>{j.counts?.answers_sent || 0} answered</span>
              <span>{j.counts?.round2 || 0} round 2</span>
              <span>{j.counts?.hired || 0} hired</span>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
