import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bell, CalendarCheck, CalendarClock, Check, ChevronRight, Heart, Rocket, IdCard, Sparkles, Star, Video, X, Gift,
} from 'lucide-react';
import { api, serverUrl, type Completeness, type Job, type Slot } from '../../api';
import { useI18n, type Key } from '../../i18n';
import JobItem from '../../components/JobItem';
import { Avatar, EmptyState, localTime, PageSkeleton, ProgressRing } from '../../components/ui';
import CandidateMatches from '../../components/CandidateMatches';

interface Todo { kind: 'offer' | 'answer' | 'interview' | 'book'; applicant_id: number; job: string; employer: string; deadline?: string | null; slot?: Slot }
interface HomeData {
  name: string;
  photo_url: string | null;
  completeness: Completeness;
  todo: Todo[];
  jobs: Job[];
  counts: Record<string, number>;
  vesumes: number;
  saved: number;
  alerts: number;
  skill_card_slug: string;
  viewers?: number;
  invites?: number;
}

// Where each missing profile item is added
const MISSING: Record<string, { key: Key; to: string }> = {
  vesume: { key: 'miss_vesume', to: '/me/vesume/new' },
  roles: { key: 'miss_roles', to: '/me/profile' },
  languages: { key: 'miss_languages', to: '/me/profile' },
  photo: { key: 'miss_photo', to: '/me/profile#photo' },
  area: { key: 'miss_area', to: '/me/profile' },
  availability: { key: 'miss_availability', to: '/me/profile' },
  headline: { key: 'miss_headline', to: '/me/profile#photo' },
  skills: { key: 'miss_skills', to: '/me/profile' },
  pay: { key: 'miss_pay', to: '/me/profile' },
  portfolio: { key: 'miss_portfolio', to: '/me/profile#portfolio' },
  career: { key: 'miss_career', to: '/me/profile#career' },
  experience: { key: 'miss_experience', to: '/me/profile#experience' },
  education: { key: 'miss_education', to: '/me/profile#education' },
  clips: { key: 'miss_clips', to: '/me/record' },
};

export default function CandidateHome() {
  const { t, lang } = useI18n();
  const [d, setD] = useState<HomeData | null>(null);
  useEffect(() => {
    api<HomeData>('/candidate/home').then(setD);
  }, []);
  if (!d) return <PageSkeleton />;
  const first = d.name.split(' ')[0];
  const hour = new Date().getHours();
  const greet = t(hour < 12 ? 'good_morning' : hour < 18 ? 'good_afternoon' : 'good_evening');
  const top = d.jobs[0];
  const cover = (j: Job) => serverUrl(j.job_video?.thumb_url || j.covers?.[0] || null);
  const active = Object.entries(d.counts).filter(([k]) => !['hired', 'not_selected', 'withdrawn', 'offer_declined'].includes(k)).reduce((a, [, n]) => a + n, 0);

  return (
    <div className="page home home-rich">
      <CandidateMatches name={d.name} photo={serverUrl(d.photo_url)} />
      <div className="home-head">
        <div>
          <div className="home-kicker">{greet}</div>
          <h1 className="home-hello">{t('hello_word')} <i>{first}</i></h1>
        </div>
        <Link to="/me/profile" aria-label={t('tab_profile')}><Avatar name={d.name} src={serverUrl(d.photo_url)} size={44} /></Link>
      </div>

      {/* What is waiting for you comes before anything to browse */}
      {d.todo.map((x) => (
        <Link key={x.kind + x.applicant_id} className={'todo-card ' + (x.kind === 'offer' ? 'interview' : x.kind)}
          to={x.kind === 'answer' ? `/me/applications/${x.applicant_id}/answer` : `/me/applications/${x.applicant_id}`}>
          <span className="todo-icon">{x.kind === 'offer' ? <Gift size={22} /> : x.kind === 'answer' ? <Video size={22} /> : x.kind === 'interview' ? <CalendarCheck size={22} /> : <CalendarClock size={22} />}</span>
          <span className="row-main">
            <span className="row-title">{t(x.kind === 'offer' ? 'todo_offer' : x.kind === 'answer' ? 'todo_answer' : x.kind === 'interview' ? 'todo_interview' : 'todo_book')}</span>
            <span className="row-sub">
              {x.job} · {x.employer}
              {x.kind === 'answer' && x.deadline && <> · {t('deadline')} {localTime(x.deadline, lang)}</>}
              {x.kind === 'interview' && x.slot && <> · {localTime(x.slot.start, lang)}</>}
            </span>
          </span>
          <ChevronRight size={20} className="chev" />
        </Link>
      ))}

      {/* Employers hiring for you, like a stories row */}
      <div className="story-row">
        <Link className="story story-add" to="/me/record">
          <span className="story-ring"><span className="story-plus"><Video size={22} /></span></span>
          <span className="story-name">{t('tab_record')}</span>
        </Link>
        {d.jobs.filter((j, i, all) => all.findIndex((x) => (x.employer || x.title) === (j.employer || j.title)) === i).slice(0, 8).map((j) => (
          <Link key={j.id} className={'story' + (j.applied ? '' : ' fresh')} to={`/j/${j.share_token}`}>
            <span className="story-ring">
              {j.covers?.[0] || j.job_video?.thumb_url
                ? <span className="story-img" style={{ backgroundImage: `url(${serverUrl(j.job_video?.thumb_url || j.covers![0])})` }} />
                : <Avatar name={j.employer || j.title} size={58} />}
            </span>
            <span className="story-name">{(j.employer || j.title).split(' ')[0]}</span>
          </Link>
        ))}
      </div>

      {top && (
        <>
          <div className="section-head"><h3>{t('jobs_for_you')}</h3><Link className="link" to="/jobs?view=swipe">{t('swipe')}</Link></div>
          <div className="next-stack">
            {d.jobs.slice(1, 3).reverse().map((j, i) => (
              <div key={j.id} className={'next-card ghost g' + (d.jobs.slice(1, 3).length - i)} style={cover(j) ? { backgroundImage: `url(${cover(j)})` } : undefined} />
            ))}
            <Link to={`/j/${top.share_token}`} className="next-card front job" style={cover(top) ? { backgroundImage: `url(${cover(top)})` } : undefined}>
              {!cover(top) && <span className="next-initials">{(top.employer || top.title).split(' ').map((w) => w[0]).slice(0, 2).join('')}</span>}
              {top.job_video && <span className="next-play"><Video size={16} /> {t('job_video')}</span>}
              <span className="next-info">
                <span className="next-name">{top.title}</span>
                <span className="next-headline">{top.employer}</span>
                <span className="next-job">
                  {top.area?.name}{!top.hide_pay && top.pay.max ? ` · ${top.pay.min ? top.pay.min.toLocaleString() + '–' : ''}${top.pay.max.toLocaleString()} ${top.pay.currency}` : ''}
                </span>
              </span>
            </Link>
            <div className="next-actions">
              <Link className="round-act pass" aria-label={t('reject')} to="/jobs?view=swipe"><X size={26} strokeWidth={2.6} /></Link>
              <Link className="round-act star" aria-label={t('super_apply')} to="/jobs?view=swipe"><Star size={22} strokeWidth={2.4} /></Link>
              <Link className="round-act like" aria-label={t('apply')} to="/jobs?view=swipe"><Check size={28} strokeWidth={2.6} /></Link>
            </div>
          </div>
        </>
      )}

      <div className="week-strip">
        <Link className="week-tile" to="/me/vesumes"><Video size={18} /><b>{d.vesumes}</b><span>{t('my_vesumes')}</span></Link>
        <Link className="week-tile" to="/me/applications"><Sparkles size={18} /><b>{active}</b><span>{t('active_applications')}</span></Link>
        <Link className="week-tile" to="/jobs?view=saved"><Heart size={18} /><b>{d.saved}</b><span>{t('saved_jobs')}</span></Link>
        <Link className="week-tile" to="/me/alerts"><Bell size={18} /><b>{d.alerts}</b><span>{t('job_alerts')}</span></Link>
      </div>

      {d.vesumes > 0 && (
        <Link to="/me/interested" className="interested-tile">
          <span className="interested-icon"><Heart size={22} fill="currentColor" /></span>
          <span className="row-main">
            <span className="row-title">{t('interested_title')}</span>
            <span className="row-sub">{d.viewers ? t('viewers_n').replace('{n}', String(d.viewers)) : t('viewers_home_sub')}</span>
          </span>
          {(d.invites || 0) > 0 && <span className="pill-count">{d.invites}</span>}
          <ChevronRight size={20} className="chev" />
        </Link>
      )}

      {d.completeness.score < 100 && (
        <div className="card profile-meter">
          <ProgressRing value={d.completeness.score} size={68} />
          <div className="row-main">
            <strong>{t('profile_strength')}</strong>
            <span className="muted small">{t('profile_strength_text')}</span>
            <div className="missing">
              {d.completeness.missing.slice(0, 3).map((m) => MISSING[m] && (
                <Link key={m} className="chip" to={MISSING[m].to}>+ {t(MISSING[m].key)}</Link>
              ))}
            </div>
          </div>
        </div>
      )}

      <div className="section-head">
        <h3>{t('jobs_for_you')}</h3>
        <Link to="/jobs" className="link">{t('see_all')}</Link>
      </div>
      {d.jobs.length === 0 ? (
        <EmptyState icon={<Sparkles size={34} />} title={t('no_matches')} text={t('no_matches_text')}
          action={<Link className="btn" to="/me/profile">{t('my_profile')}</Link>} />
      ) : (
        <div className="h-scroll">
          {d.jobs.map((j) => <JobItem key={j.id} job={j} compact />)}
        </div>
      )}

      {d.vesumes > 0 && (<>
        <Link to="/me/boost" className="list-card list-row skill-card-link boost-link">
          <span className="row-icon warn"><Rocket size={20} /></span>
          <span className="row-main"><span className="row-title">{t('boost_title')}</span><span className="row-sub">{t('boost_sub')}</span></span>
          <ChevronRight size={20} className="chev" />
        </Link>
        <Link to={`/card/${d.skill_card_slug}`} className="list-card list-row skill-card-link">
          <span className="row-icon brand"><IdCard size={20} /></span>
          <span className="row-main">
            <span className="row-title">{t('skill_card')}</span>
            <span className="row-sub">{t('skill_card_sub')}</span>
          </span>
          <ChevronRight size={20} className="chev" />
        </Link>
      </>)}
    </div>
  );
}
