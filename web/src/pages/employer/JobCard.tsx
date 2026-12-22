import { Banknote, Briefcase, Building, CalendarDays, CalendarX, Clock, EyeOff, Gift, GraduationCap, Lock, MapPin, NotebookPen } from 'lucide-react';
import type { Job } from '../../api';
import { Tag } from '../../components/Chips';
import { label, useI18n, tr } from '../../i18n';
import { htmlToText } from '../../text';

// The structured job card built by the job chat (screen E1).
export default function JobCardView({ job }: { job: Job }) {
  const { t } = useI18n();
  const about = htmlToText(job.description);
  return (
    <div className="card job-summary">
      <div className="muted small">{t('job_card')}</div>
      <h3>{job.headcount > 1 ? `${job.headcount} × ` : ''}{job.title === 'New job' ? '…' : job.title}</h3>
      <div className="facts">
        {job.area && <span><MapPin size={15} className="ico" /> {job.area.name} ({job.radius_km} km)</span>}
        {job.availability && <span><Clock size={15} className="ico" /> {label(job.availability)}</span>}
        {job.start_by && <span><CalendarDays size={15} className="ico" /> {tr('start_by').replace('{date}', job.start_by)}</span>}
        {(job.pay.min || job.pay.max) ? <span><Banknote size={15} className="ico" /> {job.pay.min ? job.pay.min.toLocaleString() : ''}{job.pay.max ? `–${job.pay.max.toLocaleString()}` : ''} {job.pay.currency} {label(job.pay.period)}</span> : null}
        {job.workplace && <span><Building size={15} className="ico" /> {label('wp_' + job.workplace)}</span>}
        {job.career_level && <span><Briefcase size={15} className="ico" /> {label('cl_' + job.career_level)}</span>}
        {(job.years_min || job.years_max) ? <span><Briefcase size={15} className="ico" /> {t('years_range').replace('{min}', String(job.years_min || 0)).replace('{max}', job.years_max ? String(job.years_max) : '+')}</span> : null}
        {job.education_level && <span><GraduationCap size={15} className="ico" /> {label('edu_' + job.education_level)}</span>}
        {job.close_date && <span><CalendarX size={15} className="ico" /> {t('apply_by')} {job.close_date}</span>}
        {job.confidential && <span><Lock size={15} className="ico" /> {t('confidential_job')}</span>}
        {job.hide_pay && <span><EyeOff size={15} className="ico" /> {t('hide_pay_job')}</span>}
        {job.shift_notes && <span><NotebookPen size={15} className="ico" /> {job.shift_notes}</span>}
      </div>
      {job.category && <div className="muted small">{job.category.name}</div>}
      {about && <div><div className="muted small">{t('about_job')}</div><p className="job-desc" dir="auto">{about}</p></div>}
      <div className="tags">
        {job.languages.map((l) => <Tag key={l.code} tone="good">{l.name}: {label(l.min_level)}+</Tag>)}
        {job.skills.map((s) => <Tag key={s.id}>{s.name}</Tag>)}
      </div>
      {!!job.benefits?.length && <div className="tags">{job.benefits.map((b) => <Tag key={b} tone="info"><Gift size={12} /> {b}</Tag>)}</div>}
      {!!job.requirements?.length && <ul className="ticks small">{job.requirements.map((r) => <li key={r}>{r}</li>)}</ul>}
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
