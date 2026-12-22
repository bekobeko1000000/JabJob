import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus } from 'lucide-react';
import { api, type Job } from '../../api';
import JobRow from '../../components/JobRow';
import { PageSkeleton } from '../../components/ui';
import { useI18n, tr } from '../../i18n';

export default function EmployerJobs() {
  const { t } = useI18n();
  const [jobs, setJobs] = useState<Job[] | null>(null);
  useEffect(() => {
    api<{ jobs: Job[] }>('/employer/jobs').then((o) => setJobs(o.jobs));
  }, []);
  return (
    <div className="page">
      <div className="screen-head">
        <div><h1 className="page-title">{t('my_jobs')}</h1></div>
        <Link className="btn" to="/employer/jobs/new"><Plus size={18} /> {t('new_job')}</Link>
      </div>
      {!jobs && <PageSkeleton cards={3} />}
      {jobs?.length === 0 && (
        <Link to="/employer/jobs/new" className="banner">{tr('first_job_banner')}</Link>
      )}
      {!!jobs?.length && (
        <div className="list-card">
          {jobs.map((j) => (
            <JobRow key={j.id} job={{ ...j, area: j.area?.name, stages: {
              new: j.counts?.sent || 0,
              shortlisted: (j.counts?.shortlisted || 0) + (j.counts?.answer_questions || 0) + (j.counts?.answers_sent || 0),
              interview: (j.counts?.round2 || 0) + (j.counts?.offer || 0),
              hired: j.counts?.hired || 0,
            } }} />
          ))}
        </div>
      )}
    </div>
  );
}
