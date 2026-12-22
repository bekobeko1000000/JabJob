import { NotebookPen } from 'lucide-react';
import JobFacts from '../../components/JobFacts';
import type { Job } from '../../api';
import { Tag } from '../../components/Chips';
import { useI18n } from '../../i18n';
import { htmlToText } from '../../text';

// The structured job card built by the job chat (screen E1).
export default function JobCardView({ job }: { job: Job }) {
  const { t } = useI18n();
  const about = htmlToText(job.description);
  return (
    <div className="card job-summary">
      {job.category && <div className="muted small">{job.category.name}</div>}
      <h3>{job.headcount > 1 ? `${job.headcount} × ` : ''}{job.title === 'New job' ? '…' : job.title}</h3>
      <JobFacts job={job} employer />
      {job.shift_notes && <p className="job-shift"><NotebookPen size={17} /> <span>{job.shift_notes}</span></p>}
            {about && <div><h4>{t('about_job')}</h4><p className="job-desc" dir="auto">{about}</p></div>}
      <div className="tags">
        {job.skills.map((s) => <Tag key={s.id}>{s.name}</Tag>)}
      </div>
      {!!job.benefits?.length && <div className="tags">{job.benefits.map((b) => <Tag key={b} tone="info">{b}</Tag>)}</div>}
      {!!job.requirements?.length && <ul className="ticks small">{job.requirements.map((r) => <li key={r}>{r}</li>)}</ul>}
      {job.vesume_prompt && (
        <div className="prompt-box"><div className="muted small">{t('vesume_prompt')}</div>{job.vesume_prompt}</div>
      )}
      {!!job.questions?.length && (
        <div>
          <h4>{t('questions')}</h4>
          <ol className="questions">{job.questions.map((q) => <li key={q.id}>{q.text}</li>)}</ol>
        </div>
      )}
      {job.is_casting && (
        <p className="small warn-text">
          Casting role: gender, playing-age and look filters switch on after JabJob approves this job.
          {job.casting_approved ? ' Approved.' : ' Waiting for approval.'}
        </p>
      )}
    </div>
  );
}
