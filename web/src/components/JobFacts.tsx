import { Award, Banknote, Briefcase, Building, CalendarDays, CalendarX, Clock, EyeOff, GraduationCap, Languages, Lock, MapPin, type LucideIcon } from 'lucide-react';
import type { Job } from '../api';
import { label, useI18n } from '../i18n';
import { payText } from './JobItem';

const day = (iso: string, lang: string) => new Date(iso).toLocaleDateString(lang === 'ar' ? 'ar-EG-u-nu-latn' : 'en-GB', { day: 'numeric', month: 'short' });

/** The job's facts as a tidy two-column grid. ``employer`` adds what only the hiring team sees. */
export default function JobFacts({ job, employer }: { job: Job; employer?: boolean }) {
  const { t, lang } = useI18n();
  const facts: [LucideIcon, string, string][] = [
    [Banknote, t('pay'), employer ? payText(job, true) : ''],
    [MapPin, t('area'), job.area ? job.area.name + (employer && job.radius_km ? ` · ${job.radius_km} ${t('km')}` : '') : ''],
    [Building, t('fact_place'), job.workplace ? label('wp_' + job.workplace) : ''],
    [Clock, t('availability'), job.availability ? label(job.availability) : ''],
    [Briefcase, t('fact_level'), job.career_level ? label('cl_' + job.career_level) : ''],
    [Award, t('experience'), !job.years_min && !job.years_max ? '' : job.years_max
      ? t('years_range').replace('{min}', String(job.years_min || 0)).replace('{max}', String(job.years_max)) : t('years_plus').replace('{n}', String(job.years_min))],
    [GraduationCap, t('education'), job.education_level && job.education_level !== 'none' ? label('edu_' + job.education_level) : ''],
    ...job.languages.map((l): [LucideIcon, string, string] => [Languages, l.name, label(l.min_level) + (employer ? '+' : '')]),
    [CalendarDays, t('fact_start'), employer && job.start_by ? day(job.start_by, lang) : ''],
    [CalendarX, t('apply_by'), job.close_date ? day(job.close_date, lang) : ''],
    [Lock, t('company_name'), employer && job.confidential ? t('confidential_job') : ''],
    [EyeOff, t('pay'), employer && job.hide_pay ? t('hide_pay_job') : ''],
  ];
  return (
    <div className="fact-grid">
      {facts.filter((f) => f[2]).map(([Icon, name, value], i) => (
        <div key={i}><Icon size={18} /><span><small>{name}</small>{value}</span></div>
      ))}
    </div>
  );
}
