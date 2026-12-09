import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { Award, BadgeCheck, Bell, BellRing, Briefcase, Building2, CalendarDays, Gift, Globe, MapPin, Star, Trophy, Users } from 'lucide-react';
import { api, serverUrl, type Job } from '../../api';
import { useI18n } from '../../i18n';
import { Avatar, EmptyState, PageSkeleton, useToast } from '../../components/ui';
import { useAuth } from '../../auth';
import JobItem from '../../components/JobItem';
import type { Company } from '../employer/Company';

export default function CompanyPage() {
  const { slug } = useParams();
  const { t } = useI18n();
  const [c, setC] = useState<Company | null>(null);
  const [missing, setMissing] = useState(false);
  const { me } = useAuth();
  const toast = useToast();
  useEffect(() => { api<Company>(`/public/company/${slug}`).then(setC).catch(() => setMissing(true)); }, [slug]);
  if (missing) return <div className="page"><EmptyState icon={<Building2 size={34} />} title={t('company_not_found')} /></div>;
  if (!c) return <PageSkeleton />;
  const follow = async () => {
    const next = !c.following;
    try {
      await api(`/candidate/follow/${c.id}`, { follow: next });
      setC({ ...c, following: next, followers: (c.followers || 0) + (next ? 1 : -1) });
      toast(t(next ? 'following_toast' : 'unfollowed_toast'), 'info');
    } catch (e: any) { toast(e.message, 'bad'); }
  };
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
          {c.founded && <span><CalendarDays size={15} /> {t('founded_in').replace('{y}', String(c.founded))}</span>}
          {c.website && <a href={c.website} target="_blank" rel="noreferrer"><Globe size={15} /> {c.website.replace(/^https?:\/\//, '')}</a>}
        </div>
        <div className="company-badges">
          {c.verified && <span className="tag good"><BadgeCheck size={13} /> {t('verified_company')}</span>}
          {c.top && <span className="tag top-tag"><Award size={13} /> {t('top_employer')}</span>}
          {c.hires > 0 && <span className="tag"><Trophy size={13} /> {t('n_hires').replace('{n}', String(c.hires))}</span>}
          {c.rating && c.rating.count > 0 && <span className="tag warn"><Star size={13} fill="currentColor" /> {c.rating.average.toFixed(1)} ({c.rating.count})</span>}
        </div>
        {me?.role === 'candidate' && (
          <button className={'btn small-btn ' + (c.following ? 'soft' : 'primary')} onClick={follow}>
            {c.following ? <BellRing size={15} /> : <Bell size={15} />} {t(c.following ? 'following' : 'follow')}
          </button>
        )}
        {!!c.followers && <span className="muted small">{t('n_followers').replace('{n}', String(c.followers))}</span>}
      </div>
      {c.about && <div className="card"><h3>{t('about_company')}</h3><p className="pre-wrap">{c.about}</p></div>}
      {!!c.benefits?.length && (
        <div className="card"><h3><Gift size={17} className="ico" /> {t('benefits')}</h3><div className="chips">{c.benefits.map((b) => <span key={b} className="chip soft">{b}</span>)}</div></div>
      )}
      {c.locations && <p className="muted small"><MapPin size={14} className="ico" /> {c.locations}</p>}
      {c.social && (c.social.linkedin || c.social.facebook || c.social.instagram) && (
        <div className="row wrap gap-s">
          {(['linkedin', 'facebook', 'instagram'] as const).filter((k) => c.social![k]).map((k) => (
            <a key={k} className="chip" href={c.social![k]} target="_blank" rel="noreferrer">{k[0].toUpperCase() + k.slice(1)}</a>
          ))}
        </div>
      )}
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
