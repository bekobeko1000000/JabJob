import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, type Job } from '../../api';
import { useAuth } from '../../auth';
import { jobStateText, useI18n, tr } from '../../i18n';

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
        <Link to="/employer/jobs/new" className="banner">{tr('first_job_banner')}</Link>
      )}
      <div className="grid">
        {jobs?.map((j) => (
          <Link key={j.id} to={j.state === 'draft' ? `/employer/jobs/${j.id}/chat` : `/employer/jobs/${j.id}`} className="card job-card">
            <div className="row between">
              <strong>{j.headcount > 1 ? `${j.headcount} × ` : ''}{j.title}</strong>
              <span className={'tag ' + (j.state === 'published' ? 'good' : j.state === 'pending' ? 'warn' : 'muted')}>{jobStateText(j.state)}</span>
            </div>
            <div className="muted small">{j.area?.name}</div>
            <div className="counts">
              <span>{tr('cnt_new').replace('{n}', String(j.counts?.sent || 0))}</span>
              <span>{tr('cnt_short_n').replace('{n}', String((j.counts?.shortlisted || 0) + (j.counts?.answer_questions || 0)))}</span>
              <span>{tr('cnt_answered_n').replace('{n}', String(j.counts?.answers_sent || 0))}</span>
              <span>{tr('cnt_round2_n').replace('{n}', String(j.counts?.round2 || 0))}</span>
              {!!j.counts?.offer && <span>{tr('cnt_offer_n').replace('{n}', String(j.counts.offer))}</span>}
              <span>{tr('cnt_hired_n').replace('{n}', String(j.counts?.hired || 0))}</span>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
