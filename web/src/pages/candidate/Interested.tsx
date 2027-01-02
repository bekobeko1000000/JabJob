import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { BadgeCheck, ChevronRight, Eye, PartyPopper, Star } from 'lucide-react';
import { api, ApiError, serverUrl, type Viewer } from '../../api';
import { useI18n } from '../../i18n';
import { ago, Avatar, EmptyState, PageSkeleton, useToast } from '../../components/ui';

interface Invite {
  id: number; state: 'open' | 'applied' | 'declined'; date: string;
  job: { id: number; title: string; token: string; open: boolean; area: string | null };
  employer: string | null; employer_photo: string | null; verified: boolean; applicant_id: number | null;
}
export interface Match {
  applicant_id: number; status: string; job: { id: number; title: string; token: string };
  employer: string | null; employer_photo: string | null; date: string; super: boolean;
}
interface Interested { invites: Invite[]; matches: Match[]; viewers: Viewer[]; super_left: number }
type Tab = 'invites' | 'matches' | 'viewed';

// "Interested in you": employers who invited you, matched with you, or looked at your Vesume.
export default function Interested() {
  const { t, lang } = useI18n();
  const toast = useToast();
  const nav = useNavigate();
  const [params, setParams] = useSearchParams();
  const [d, setD] = useState<Interested | null>(null);
  const [busy, setBusy] = useState(0);
  const load = () => api<Interested>('/candidate/interested').then((x) => {
    setD(x);
    if (!params.get('tab')) setParams({ tab: x.invites.some((i) => i.state === 'open') ? 'invites' : x.matches.length ? 'matches' : 'viewed' }, { replace: true });
  });
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  if (!d) return <PageSkeleton />;
  const tab = (params.get('tab') as Tab) || 'invites';
  const openInvites = d.invites.filter((i) => i.state === 'open');

  const answer = async (inv: Invite, accept: boolean) => {
    setBusy(inv.id);
    try {
      const out = await api<{ match: Match | null }>(`/candidate/invites/${inv.id}/answer`, { accept });
      if (out.match) { toast(t('its_a_match'), 'good'); nav(`/me/applications/${out.match.applicant_id}`); return; }
      await load();
    } catch (e) {
      if (e instanceof ApiError && e.code === 'vesume_required') { nav(`/j/${inv.job.token}/interview`); return; }
      toast((e as ApiError).message, 'bad');
    }
    setBusy(0);
  };

  const tabs: [Tab, string, number][] = [
    ['invites', t('int_invites'), openInvites.length],
    ['matches', t('int_matches'), d.matches.length],
    ['viewed', t('int_viewed'), d.viewers.length],
  ];

  return (
    <div className="page narrow-page interested">
      <h1 className="page-title">{t('interested_title')}</h1>
      <p className="muted">{t('interested_sub')}</p>
      <div className="segmented full">
        {tabs.map(([k, name, n]) => (
          <button key={k} className={tab === k ? 'on' : ''} onClick={() => setParams({ tab: k }, { replace: true })}>
            {name}{n ? <span className="seg-count">{n}</span> : null}
          </button>
        ))}
      </div>

      {tab === 'invites' && (d.invites.length === 0 ? (
        <EmptyState icon={<Star size={34} />} title={t('int_no_invites')} text={t('int_no_invites_text')} />
      ) : d.invites.map((inv) => (
        <div key={inv.id} className={'card invite-card ' + inv.state}>
          <div className="row">
            <Avatar name={inv.employer || t('confidential_company')} src={serverUrl(inv.employer_photo)} size={46} />
            <div className="row-main">
              <span className="row-title">{inv.job.title}</span>
              <span className="row-sub">{inv.employer || t('confidential_company')} {inv.verified && <BadgeCheck size={13} className="verified" />}
                {inv.job.area ? ` · ${inv.job.area}` : ''} · {ago(inv.date, lang)}</span>
            </div>
          </div>
          {inv.state === 'open' && inv.job.open ? (<>
            <p className="small">{t('int_invite_text')}</p>
            <div className="row-actions">
              <button className="btn lime grow" disabled={busy === inv.id} onClick={() => answer(inv, true)}><Star size={15} /> {t('int_apply_now')}</button>
              <Link className="btn ghost" to={`/j/${inv.job.token}`}>{t('job_details')}</Link>
              <button className="btn ghost" disabled={busy === inv.id} onClick={() => answer(inv, false)}>{t('int_not_now')}</button>
            </div>
          </>) : (
            <p className="small muted">
              {inv.state === 'applied' ? <Link to={`/me/applications/${inv.applicant_id}`}>{t('int_applied')}</Link>
                : inv.state === 'declined' ? t('int_declined') : t('job_closed')}
            </p>
          )}
        </div>
      )))}

      {tab === 'matches' && (d.matches.length === 0 ? (
        <EmptyState icon={<PartyPopper size={34} />} title={t('int_no_matches')} text={t('int_no_matches_text')}
          action={<Link className="btn" to="/jobs?view=swipe">{t('swipe_jobs')}</Link>} />
      ) : (
        <div className="list-card">
          {d.matches.map((m) => (
            <Link key={m.applicant_id} className="list-row" to={`/me/applications/${m.applicant_id}`}>
              <Avatar name={m.employer || t('confidential_company')} src={serverUrl(m.employer_photo)} size={42} />
              <span className="row-main">
                <span className="row-title">{m.job.title} {m.super && <Star size={13} fill="currentColor" className="super-ico" />}</span>
                <span className="row-sub">{m.employer || t('confidential_company')} · {t(`status_${m.status}` as never)} · {ago(m.date, lang)}</span>
              </span>
              <ChevronRight size={18} className="chev" />
            </Link>
          ))}
        </div>
      ))}

      {tab === 'viewed' && (d.viewers.length === 0 ? (
        <EmptyState icon={<Eye size={34} />} title={t('viewers_none')} text={t('viewers_none_text')}
          action={<Link className="btn" to="/me/vesume/new">{t('record_vesume_short')}</Link>} />
      ) : (<>
        <p className="muted small">{t('viewers_sub')}</p>
        <div className="list-card">
          {d.viewers.map((v, i) => {
            const name = v.name || t('confidential_company');
            const body = (<>
              <Avatar name={name} src={serverUrl(v.photo_url)} size={42} />
              <span className="row-main">
                <span className="row-title">{name} {v.verified && <BadgeCheck size={14} className="verified" />}</span>
                <span className="row-sub">
                  {v.job ? `${t('viewers_for')} ${v.job} · ` : ''}{ago(v.last, lang)}
                  {v.count > 1 ? ` · ${t('viewers_times').replace('{n}', String(v.count))}` : ''}
                </span>
              </span>
              {(v.job_token || v.slug) && <ChevronRight size={18} className="chev" />}
            </>);
            return v.job_token ? <Link key={v.employer_id ?? `hidden-${i}`} className="list-row" to={`/j/${v.job_token}`}>{body}</Link>
              : v.slug ? <Link key={v.employer_id ?? `hidden-${i}`} className="list-row" to={`/c/${v.slug}`}>{body}</Link>
              : <div key={v.employer_id ?? `hidden-${i}`} className="list-row">{body}</div>;
          })}
        </div>
      </>))}
    </div>
  );
}
