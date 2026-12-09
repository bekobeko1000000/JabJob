import TopEmployers from '../components/TopEmployers';
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { BellPlus, BellRing, Heart, Layers, Search, SearchX, SlidersHorizontal } from 'lucide-react';
import { api, type Job } from '../api';
import { useAuth } from '../auth';
import { useI18n, type Key } from '../i18n';
import { activeCount, JobFilterFields, Sheet, toParams, type FilterValues } from '../components/Filters';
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
  const [f, setF] = useState<FilterValues>(() => {
    const u = new URLSearchParams(location.search);
    return Object.fromEntries(['role_id', 'city', 'availability', 'category_id', 'quick'].map((k) => [k, u.get(k) || '']));
  });
  const [sheet, setSheet] = useState(false);
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [total, setTotal] = useState(0);
  const [alertBusy, setAlertBusy] = useState(false);
  const setOne = (k: string, v: string) => setF((x) => ({ ...x, [k]: v }));
  const quick = useMemo(() => new Set((f.quick || '').split(',').filter(Boolean)), [f.quick]);
  const toggleQuick = (k: string) => {
    const next = new Set(quick);
    if (next.has(k)) next.delete(k); else next.add(k);
    setOne('quick', [...next].join(','));
  };
  const key = JSON.stringify(f);

  useEffect(() => {
    setJobs(null);
    if (view === 'saved') {
      api<{ jobs: Job[] }>('/candidate/saved').then((o) => setJobs(o.jobs)).catch(() => setJobs([]));
      return;
    }
    const params = toParams(f);
    if (q.trim()) params.set('q', q.trim());
    // Wait a moment while typing before searching
    const timer = setTimeout(() => {
      api<{ jobs: Job[]; total: number }>('/public/jobs?' + params.toString())
        .then((o) => { setJobs(o.jobs); setTotal(o.total); }).catch(() => setJobs([]));
    }, q ? 300 : 0);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q, key, me?.role, view]);

  const makeAlert = async () => {
    setAlertBusy(true);
    try {
      await api('/candidate/alerts', { q: q.trim(), role_id: f.role_id || null, city: f.city || null, availability: f.availability || null });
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
          <div className="quick-row">
            <button className={'chip filter-btn' + (activeCount(f, ['quick']) ? ' on' : '')} onClick={() => setSheet(true)}>
              <SlidersHorizontal size={14} /> {t('filters')}{activeCount(f, ['quick']) ? ` (${activeCount(f, ['quick'])})` : ''}
            </button>
            {(['today', 'remote', 'few', ...(isCand ? ['near'] : [])] as string[]).map((k) => (
              <button key={k} className={'chip' + (quick.has(k) ? ' on' : '')} onClick={() => toggleQuick(k)}>{t(('quick_' + k) as Key)}</button>
            ))}
          </div>
          {catalog && (
            <Sheet open={sheet} title={t('filters')} count={jobs ? total : undefined} onClose={() => setSheet(false)}
              onReset={() => setF({ quick: f.quick })}>
              <JobFilterFields f={f} set={setOne} catalog={catalog} />
            </Sheet>
          )}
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
      {view === 'swipe' && jobs && jobs.length > 0 && <JobSwipe key={q + key} jobs={jobs} />}
      <div className="grid" hidden={view === 'swipe'}>
        {jobs?.map((j) => (
          <JobItem key={j.id} job={j} onSaved={(s) => view === 'saved' && !s && setJobs((xs) => xs && xs.filter((x) => x.id !== j.id))} />
        ))}
      </div>
    </div>
  );
}
