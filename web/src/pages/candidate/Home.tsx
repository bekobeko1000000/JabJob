import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CalendarCheck, CalendarClock, ChevronRight, Heart, Rocket, IdCard, Sparkles, Video,
} from 'lucide-react';
import { api, serverUrl, type Completeness, type Job, type Slot } from '../../api';
import { useI18n, type Key } from '../../i18n';
import JobItem from '../../components/JobItem';
import { Avatar, EmptyState, localTime, PageSkeleton, ProgressRing } from '../../components/ui';
import CandidateMatches from '../../components/CandidateMatches';

interface Todo { kind: 'answer' | 'interview' | 'book'; applicant_id: number; job: string; employer: string; deadline?: string | null; slot?: Slot }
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
  const active = Object.entries(d.counts).filter(([k]) => !['hired', 'not_selected'].includes(k)).reduce((a, [, n]) => a + n, 0);

  return (
    <div className="page home">
      <CandidateMatches name={d.name} photo={serverUrl(d.photo_url)} />
      <div className="greet">
        <div className="studio-kicker">
          <span>{greet}</span>
          <Avatar name={d.name} src={serverUrl(d.photo_url)} size={30} />
        </div>
        <h1 className="studio-title">{t('hello_word')}<br /><i>{first}</i></h1>
      </div>

      <div className="bento">
        <Link to="/me/vesumes" className="tile ink">
          <span className="tile-label">{t('my_vesumes')}</span>
          <span className="tile-num">{d.vesumes}</span>
          <span className="tile-sub"><Video size={14} /> {d.vesumes ? t('my_vesumes') : t('miss_vesume')}</span>
        </Link>
        <Link to="/me/applications" className="tile cobalt">
          <span className="tile-label">{t('active_applications')}</span>
          <span className="tile-num">{String(active).padStart(2, '0')}</span>
          <span className="tile-sub"><Sparkles size={14} /> {t('tab_applications')}</span>
        </Link>
      </div>

      {d.todo.map((x) => (
        <Link key={x.kind + x.applicant_id} className={'todo-card ' + x.kind}
          to={x.kind === 'answer' ? `/me/applications/${x.applicant_id}/answer` : `/me/applications/${x.applicant_id}`}>
          <span className="todo-icon">{x.kind === 'answer' ? <Video size={22} /> : x.kind === 'interview' ? <CalendarCheck size={22} /> : <CalendarClock size={22} />}</span>
          <span className="row-main">
            <span className="row-title">{t(x.kind === 'answer' ? 'todo_answer' : x.kind === 'interview' ? 'todo_interview' : 'todo_book')}</span>
            <span className="row-sub">
              {x.job} · {x.employer}
              {x.kind === 'answer' && x.deadline && <> · {t('deadline')} {localTime(x.deadline, lang)}</>}
              {x.kind === 'interview' && x.slot && <> · {localTime(x.slot.start, lang)}</>}
            </span>
          </span>
          <ChevronRight size={20} className="chev" />
        </Link>
      ))}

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

      <div className="mini-stats">
        <Link to="/jobs?view=saved"><b>{d.saved}</b><span>{t('saved_jobs')}</span></Link>
        <Link to="/me/alerts"><b>{d.alerts}</b><span>{t('job_alerts')}</span></Link>
        <Link to="/me/profile"><b>{d.completeness.score}</b><span>{t('profile_strength')}</span></Link>
        <Link to="/me/vesume/new"><b><Video size={22} /></b><span>{t('record_vesume_short')}</span></Link>
      </div>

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
