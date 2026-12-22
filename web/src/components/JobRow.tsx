import { ChevronRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { jobStateText, useI18n, type Key } from '../i18n';

export interface JobRowData { id: number; title: string; state: string; headcount?: number; area?: string | null; applicants?: number; stages: { new: number; shortlisted: number; interview: number; hired: number } }
const STAGES = ['new', 'shortlisted', 'interview', 'hired'] as const;

/** One of the employer's jobs in a list: what it is, how many people are new, and where everyone stands. */
export default function JobRow({ job }: { job: JobRowData }) {
  const { t } = useI18n();
  const draft = job.state === 'draft';
  const sub = [job.area, job.applicants !== undefined && t('n_applicants').replace('{n}', String(job.applicants))].filter(Boolean).join(' · ');
  return (
    <Link className="job-row job-card" to={draft ? `/employer/jobs/${job.id}/chat` : `/employer/jobs/${job.id}`}>
      <span className="job-row-top">
        <span className="row-main">
          <span className="row-title">{(job.headcount || 0) > 1 ? `${job.headcount} × ` : ''}{job.title}</span>
          {sub && <span className="row-sub">{sub}</span>}
        </span>
        {job.state !== 'published' ? <span className={'tag ' + (job.state === 'pending' ? 'warn' : 'muted')}>{jobStateText(job.state)}</span>
          : job.stages.new > 0 && <span className="new-pill">{t('cnt_new').replace('{n}', String(job.stages.new))}</span>}
        <ChevronRight size={18} className="chev" />
      </span>
      {!draft && (
        <span className="stage-line">
          {STAGES.map((k) => (
            <span key={k} className={k + (job.stages[k] ? ' has' : '')}><span><b>{job.stages[k]}</b> {t(('funnel_' + k) as Key)}</span></span>
          ))}
        </span>
      )}
    </Link>
  );
}
