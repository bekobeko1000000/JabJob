import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, type Job } from '../api';
import { useAuth } from '../auth';
import { label, useI18n } from '../i18n';
import { PageSkeleton } from '../components/ui';

type ListedJob = Job & { match?: boolean };

/** Candidates browse and search open jobs; jobs for their roles come first. */
export default function FindJobs() {
  const { me, catalog } = useAuth();
  const { t } = useI18n();
  const [q, setQ] = useState('');
  const [roleId, setRoleId] = useState('');
  const [city, setCity] = useState('');
  const [availability, setAvailability] = useState('');
  const [jobs, setJobs] = useState<ListedJob[] | null>(null);
  const cities = useMemo(() => [...new Set((catalog?.areas || []).map((a) => a.city))].sort(), [catalog]);

  useEffect(() => {
    const params = new URLSearchParams();
    if (q.trim()) params.set('q', q.trim());
    if (roleId) params.set('role_id', roleId);
    if (city) params.set('city', city);
    if (availability) params.set('availability', availability);
    // Wait a moment while typing before searching
    const timer = setTimeout(() => {
      api<{ jobs: ListedJob[] }>('/public/jobs?' + params.toString()).then((o) => setJobs(o.jobs)).catch(() => setJobs([]));
    }, q ? 300 : 0);
    return () => clearTimeout(timer);
  }, [q, roleId, city, availability, me?.role]);

  const pay = (j: ListedJob) =>
    j.pay && (j.pay.min || j.pay.max)
      ? `${[j.pay.min, j.pay.max].filter(Boolean).map((n) => n.toLocaleString()).join('–')} ${j.pay.currency} ${label(j.pay.period)}`
      : '';

  return (
    <div className="page find-jobs">
      <h2>{t('find_jobs')}</h2>
      <input className="search" type="search" placeholder={t('search_jobs')} value={q} onChange={(e) => setQ(e.target.value)} />
      <div className="filters">
        <select value={roleId} onChange={(e) => setRoleId(e.target.value)} aria-label={t('all_roles')}>
          <option value="">{t('all_roles')}</option>
          {catalog?.roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
        </select>
        <select value={city} onChange={(e) => setCity(e.target.value)} aria-label={t('all_cities')}>
          <option value="">{t('all_cities')}</option>
          {cities.map((c) => <option key={c} value={c}>{catalog?.areas.find((a) => a.city === c)?.city_name || c}</option>)}
        </select>
        <select value={availability} onChange={(e) => setAvailability(e.target.value)} aria-label={t('availability')}>
          <option value="">{t('any_job_type')}</option>
          {catalog?.availability.map((a) => <option key={a} value={a}>{label(a)}</option>)}
        </select>
      </div>
      {jobs === null && <PageSkeleton />}
      {jobs?.length === 0 && <p className="muted">{t('no_jobs_found')}</p>}
      <div className="grid">
        {jobs?.map((j) => (
          <Link key={j.id} to={`/j/${j.share_token}`} className="card job-card">
            <div className="row between">
              <strong>{j.headcount > 1 ? `${j.headcount} × ` : ''}{j.title}</strong>
              {j.applied ? <span className="tag good">✓</span> : j.match ? <span className="tag match">{t('for_you')}</span> : null}
            </div>
            <div className="muted small">{j.employer}</div>
            <div className="facts small">
              {j.area && <span>📍 {j.area.name}</span>}
              {j.availability && <span>🕒 {label(j.availability)}</span>}
              {pay(j) && <span>💰 {pay(j)}</span>}
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
