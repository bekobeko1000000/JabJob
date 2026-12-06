import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { Award, BadgeCheck, Briefcase, Building2, Globe, MapPin, Star, Trophy, Users } from 'lucide-react';
import { api, serverUrl, type Job } from '../../api';
import { useI18n } from '../../i18n';
import { Avatar, EmptyState, PageSkeleton } from '../../components/ui';
import JobItem from '../../components/JobItem';
import type { Company } from '../employer/Company';

export default function CompanyPage() {
  const { slug } = useParams();
  const { t } = useI18n();
  const [c, setC] = useState<Company | null>(null);
  const [missing, setMissing] = useState(false);
  useEffect(() => { api<Company>(`/public/company/${slug}`).then(setC).catch(() => setMissing(true)); }, [slug]);
  if (missing) return <div className="page"><EmptyState icon={<Building2 size={34} />} title={t('company_not_found')} /></div>;
  if (!c) return <PageSkeleton />;
  return (
    <div className="page company-page">
      <div className="company-cover">
        {c.photos[0] && <img src={serverUrl(c.photos[0].url)} alt="" />}
      </div>
      <div className="company-head">
        <Avatar name={c.name} src={serverUrl(c.logo)} size={84} />
        <h1 className="page-title">{c.name} {c.verified && <BadgeCheck size={22} className="verified" />}</h1>
        <div className="company-facts">
          {c.industry && <span><Briefcase size={15} /> {c.industry}</span>}
          {c.city && <span><MapPin size={15} /> {c.city}</span>}
          {c.size && <span><Users size={15} /> {c.size}</span>}
          {c.website && <a href={c.website} target="_blank" rel="noreferrer"><Globe size={15} /> {c.website.replace(/^https?:\/\//, '')}</a>}
        </div>
        <div className="company-badges">
          {c.verified && <span className="tag good"><BadgeCheck size={13} /> {t('verified_company')}</span>}
          {c.top && <span className="tag top-tag"><Award size={13} /> {t('top_employer')}</span>}
          {c.hires > 0 && <span className="tag"><Trophy size={13} /> {t('n_hires').replace('{n}', String(c.hires))}</span>}
          {c.rating && c.rating.count > 0 && <span className="tag warn"><Star size={13} fill="currentColor" /> {c.rating.average.toFixed(1)} ({c.rating.count})</span>}
        </div>
      </div>
      {c.about && <div className="card"><h3>{t('about_company')}</h3><p className="pre-wrap">{c.about}</p></div>}
      {c.photos.length > 1 && (
        <div className="h-scroll company-photos">
          {c.photos.map((p) => <img key={p.id} src={serverUrl(p.url)} alt={p.caption} loading="lazy" />)}
        </div>
      )}
      <div className="section-head"><h3>{t('open_jobs')} · {c.jobs.length}</h3></div>
      {c.jobs.length === 0 ? <p className="muted">{t('no_open_jobs')}</p> : (
        <div className="grid">{c.jobs.map((j: Job) => <JobItem key={j.id} job={j} />)}</div>
      )}
    </div>
  );
}
