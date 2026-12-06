import TopEmployers from '../components/TopEmployers';
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { BellPlus, BellRing, Heart, Layers, Search, SearchX } from 'lucide-react';
import { api, type Job } from '../api';
import { useAuth } from '../auth';
import { label, useI18n } from '../i18n';
import { EmptyState, PageSkeleton, useToast } from '../components/ui';
import JobItem from '../components/JobItem';
import JobSwipe from '../components/JobSwipe';

/** Browse and search open jobs; for a candidate, best matches first, plus saved jobs and alerts. */
export default function FindJobs() {
  const { me, catalog } = useAuth();
  const { t } = useI18n();
  const toast = useToast();
  const isCand = me?.role === 'candidate';
  const [view, setView] = useState<'all' | 'saved' | 'swipe'>(() => { const v = new URLSearchParams(location.search).get('view'); return v === 'saved' || v === 'swipe' ? v : 'all'; });
  const [q, setQ] = useState('');
  const [roleId, setRoleId] = useState('');
  const [city, setCity] = useState('');
  const [availability, setAvailability] = useState('');
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [alertBusy, setAlertBusy] = useState(false);
  const cities = useMemo(() => [...new Set((catalog?.areas || []).map((a) => a.city))].sort(), [catalog]);

  useEffect(() => {
    setJobs(null);
    if (view === 'saved') {
      api<{ jobs: Job[] }>('/candidate/saved').then((o) => setJobs(o.jobs)).catch(() => setJobs([]));
      return;
    }
    const params = new URLSearchParams();
    if (q.trim()) params.set('q', q.trim());
    if (roleId) params.set('role_id', roleId);
    if (city) params.set('city', city);
    if (availability) params.set('availability', availability);
    // Wait a moment while typing before searching
    const timer = setTimeout(() => {
      api<{ jobs: Job[] }>('/public/jobs?' + params.toString()).then((o) => setJobs(o.jobs)).catch(() => setJobs([]));
    }, q ? 300 : 0);
    return () => clearTimeout(timer);
  }, [q, roleId, city, availability, me?.role, view]);

  const makeAlert = async () => {
    setAlertBusy(true);
    try {
      await api('/candidate/alerts', { q: q.trim(), role_id: roleId || null, city: city || null, availability: availability || null });
      toast(t('alert_created'));
    } catch (e: any) {
      toast(e.message, 'bad');
    } finally {
      setAlertBusy(false);
    }
  };

  return (
    <div className={'page find-jobs' + (view === 'swipe' ? ' swipe-view' : '')}>
      <div className="page-head">
        <h1 className="page-title">{t('find_jobs')}</h1>
        {isCand && (
          <Link to="/me/alerts" className="icon-btn" title={t('job_alerts')} aria-label={t('job_alerts')}><BellRing size={21} /></Link>
        )}
      </div>
      {isCand && (
        <div className="segmented">
          <button className={view === 'swipe' ? 'on' : ''} onClick={() => setView('swipe')}><Layers size={15} /> {t('swipe')}</button>
          <button className={view === 'all' ? 'on' : ''} onClick={() => setView('all')}><Search size={15} /> {t('all_jobs')}</button>
          <button className={view === 'saved' ? 'on' : ''} onClick={() => setView('saved')}><Heart size={15} /> {t('saved_jobs')}</button>
        </div>
      )}
      {view !== 'saved' && (
        <>
          <div className="search-wrap">
            <Search size={18} />
            <input className="search" type="search" placeholder={t('search_jobs')} value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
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
          {isCand && (
            <button className="btn soft small-btn alert-btn" onClick={makeAlert} disabled={alertBusy}>
              <BellPlus size={16} /> {t('alert_me')}
            </button>
          )}
        </>
      )}
      {view === 'all' && !q && <TopEmployers />}
      {jobs === null && <PageSkeleton cards={4} />}
      {jobs?.length === 0 &&
        (view === 'saved' ? (
          <EmptyState icon={<Heart size={34} />} title={t('saved_empty')} text={t('saved_empty_text')} />
        ) : (
          <EmptyState icon={<SearchX size={34} />} title={t('no_jobs_found')} />
        ))}
      {view === 'swipe' && jobs && jobs.length > 0 && <JobSwipe key={[q, roleId, city, availability].join('|')} jobs={jobs} />}
      <div className="grid" hidden={view === 'swipe'}>
        {jobs?.map((j) => (
          <JobItem key={j.id} job={j} onSaved={(s) => view === 'saved' && !s && setJobs((xs) => xs && xs.filter((x) => x.id !== j.id))} />
        ))}
      </div>
    </div>
  );
}
