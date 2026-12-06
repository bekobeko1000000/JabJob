import { Banknote, CalendarDays, Clock, MapPin, NotebookPen } from 'lucide-react';
import type { Job } from '../../api';
import { Tag } from '../../components/Chips';
import { label, useI18n, tr } from '../../i18n';

// The structured job card built by the job chat (screen E1).
export default function JobCardView({ job }: { job: Job }) {
  const { t } = useI18n();
  return (
    <div className="card job-summary">
      <div className="muted small">{t('job_card')}</div>
      <h3>{job.headcount > 1 ? `${job.headcount} × ` : ''}{job.title === 'New job' ? '…' : job.title}</h3>
      <div className="facts">
        {job.area && <span><MapPin size={15} className="ico" /> {job.area.name} ({job.radius_km} km)</span>}
        {job.availability && <span><Clock size={15} className="ico" /> {label(job.availability)}</span>}
        {job.start_by && <span><CalendarDays size={15} className="ico" /> {tr('start_by').replace('{date}', job.start_by)}</span>}
        {(job.pay.min || job.pay.max) ? <span><Banknote size={15} className="ico" /> {job.pay.min ? job.pay.min.toLocaleString() : ''}{job.pay.max ? `–${job.pay.max.toLocaleString()}` : ''} {job.pay.currency} {label(job.pay.period)}</span> : null}
        {job.shift_notes && <span><NotebookPen size={15} className="ico" /> {job.shift_notes}</span>}
      </div>
      <div className="tags">
        {job.languages.map((l) => <Tag key={l.code} tone="good">{l.name}: {label(l.min_level)}+</Tag>)}
        {job.skills.map((s) => <Tag key={s.id}>{s.name}</Tag>)}
      </div>
      {job.vesume_prompt && (
        <div className="prompt-box"><div className="muted small">{t('vesume_prompt')}</div>{job.vesume_prompt}</div>
      )}
      {!!job.questions?.length && (
        <div>
          <div className="muted small">{t('questions')}</div>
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
