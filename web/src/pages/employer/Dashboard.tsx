import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  BadgeCheck, CalendarCheck, Check, Clock, ChevronRight, Eye, FileEdit, MapPin, Plus, Sparkles, Star, ThumbsUp, Trophy, Video, X,
} from 'lucide-react';
import { api, serverUrl } from '../../api';
import { useAuth } from '../../auth';
import { jobStateText, useI18n, type Key } from '../../i18n';
import { haptic } from '../../theme';
import { Avatar, PageSkeleton, ago, localTime } from '../../components/ui';

type TodoKind = 'review' | 'answers' | 'draft' | 'no_answers' | 'slots' | 'filled' | 'verify';
const TODO_ICON = { review: Eye, answers: Video, draft: FileEdit, no_answers: Clock, slots: CalendarCheck, filled: Trophy, verify: BadgeCheck };
type Funnel = { new: number; shortlisted: number; interview: number; hired: number };
interface NextUp { id: number; job_id: number; job: string; name: string; photo: string | null; thumb: string | null; headline: string; match_score: number; super: boolean; area: string }
interface Dash {
  company: { name: string; logo: string | null; verified: boolean; slug: string; complete: boolean };
  stats: { open_jobs: number; new_applicants: number; to_review: number; shortlisted: number; interviews: number; hired: number };
  todo: { kind: TodoKind; job_id: number; job: string; count: number }[];
  interviews: { id: number; start: string; job: string; candidate: string; applicant_id: number; mode: string }[];
  recent: { id: number; name: string; photo: string | null; status: string; job: string; job_id: number; date: string; match_score: number }[];
  chart: { day: string; count: number }[];
  jobs: { id: number; title: string; state: string; applicants: number; cover?: string | null; area?: string; funnel?: Funnel; new_today?: number }[];
  review_faces?: { name: string; photo: string | null }[];
  next_up?: NextUp[];
  week?: { views: number; shortlisted: number };
}

const FUNNEL_KEYS: (keyof Funnel)[] = ['new', 'shortlisted', 'interview', 'hired'];

/** Employer home: who to look at next (a card stack you can act on), new faces, today, and every job at a glance. */
export default function EmployerDashboard() {
  const { me } = useAuth();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [d, setD] = useState<Dash | null>(null);
  useEffect(() => { api<Dash>('/employer/dashboard').then(setD); }, []);
  if (!d) return <PageSkeleton />;
  const todoLink = (x: Dash['todo'][0]) =>
    ({
      review: `/employer/jobs/${x.job_id}/deck`,
      answers: `/employer/jobs/${x.job_id}/shortlist?tab=answered`,
      no_answers: `/employer/jobs/${x.job_id}/shortlist?tab=asked`,
      slots: `/employer/jobs/${x.job_id}#slots`,
      filled: `/employer/jobs/${x.job_id}`,
      verify: '/employer/company#verify',
      draft: `/employer/jobs/${x.job_id}/chat`,
    })[x.kind];
  const hour = new Date().getHours();
  const greet = t(hour < 12 ? 'good_morning' : hour < 18 ? 'good_afternoon' : 'good_evening');
  const first = (me?.name || '').split(' ')[0];
  const next = d.next_up || [];
  const top = next[0];
  const deckLink = top ? `/employer/jobs/${top.job_id}/deck` : '/employer/talent';
  const go = (to: string, buzz = 10) => { haptic(buzz); nav(to); };
  const others = d.todo.filter((x) => x.kind !== 'review');
  const today = d.interviews.filter((s) => new Date(s.start.replace(' ', 'T') + 'Z').toDateString() === new Date().toDateString());
  const max = Math.max(1, ...d.chart.map((c) => c.count));
  const total14 = d.chart.reduce((a, c) => a + c.count, 0);

  return (
    <div className="page dashboard home-rich">
      <div className="home-head">
        <div>
          <div className="home-kicker">
            {d.company.name} {d.company.verified && <BadgeCheck size={14} className="verified" />}
          </div>
          <h1 className="home-hello">{greet}, <i>{first}</i></h1>
        </div>
        <Link to="/employer/company" aria-label={t('tab_company')}><Avatar name={d.company.name} src={serverUrl(d.company.logo)} size={44} /></Link>
      </div>

      {/* New faces, like a stories row: tap one to see them in the deck */}
      <div className="story-row" aria-label={t('dash_new_faces')}>
        <Link className="story story-add" to="/employer/jobs/new">
          <span className="story-ring"><span className="story-plus"><Plus size={22} /></span></span>
          <span className="story-name">{t('tab_post')}</span>
        </Link>
        {d.recent.map((r) => (
          <Link key={r.id} className={'story' + (r.status === 'sent' ? ' fresh' : '')} to={r.status === 'sent' ? `/employer/jobs/${r.job_id}/deck` : `/employer/jobs/${r.job_id}/pipeline`}>
            <span className="story-ring"><Avatar name={r.name} src={serverUrl(r.photo)} size={58} /></span>
            <span className="story-name">{r.name.split(' ')[0]}</span>
          </Link>
        ))}
        <Link className="story" to="/employer/talent">
          <span className="story-ring talent"><span className="story-plus"><Sparkles size={22} /></span></span>
          <span className="story-name">{t('tab_talent')}</span>
        </Link>
      </div>

      {/* Next up: a stack of the Vesumes waiting, with the deck's own buttons */}
      <div className="section-head"><h3>{top ? t('dash_next_up') : t(others.length ? 'dash_no_new' : 'dash_all_caught_up')}</h3>
        {d.stats.to_review > 0 && <Link className="link" to={deckLink}>{t('dash_swipe_all').replace('{n}', String(d.stats.to_review))}</Link>}
      </div>
      {top ? (
        <div className="next-stack">
          {next.slice(1, 3).reverse().map((n, i) => (
            <div key={n.id} className={'next-card ghost g' + (next.slice(1, 3).length - i)}
              style={n.thumb ? { backgroundImage: `url(${serverUrl(n.thumb)})` } : undefined} />
          ))}
          <Link to={deckLink} className="next-card front" style={top.thumb ? { backgroundImage: `url(${serverUrl(top.thumb)})` } : undefined}>
            {!top.thumb && <span className="next-initials">{top.name.split(' ').map((w) => w[0]).slice(0, 2).join('')}</span>}
            <span className="next-play"><Video size={16} /> Vesume</span>
            {top.super && <span className="next-super"><Star size={14} fill="currentColor" /> {t('super_apply')}</span>}
            <span className="next-info">
              <span className="next-name">{top.name}{top.match_score > 0 && <span className="next-match">{t('pct_match').replace('{n}', String(Math.round(top.match_score)))}</span>}</span>
              {top.headline && <span className="next-headline">{top.headline}</span>}
              <span className="next-job">{top.job}{top.area ? <> · <MapPin size={12} /> {top.area}</> : null}</span>
            </span>
          </Link>
          <div className="next-actions">
            <button className="round-act pass" aria-label={t('reject')} onClick={() => go(deckLink)}><X size={26} strokeWidth={2.6} /></button>
            <button className="round-act star" aria-label={t('super_apply')} onClick={() => go(deckLink)}><Star size={22} strokeWidth={2.4} /></button>
            <button className="round-act like" aria-label={t('shortlist')} onClick={() => go(deckLink, 16)}><Check size={28} strokeWidth={2.6} /></button>
          </div>
        </div>
      ) : (
        <Link className="caught-up" to="/employer/talent">
          <span className="caught-faces">
            {(d.review_faces || []).slice(0, 3).map((f, i) => <Avatar key={i} name={f.name} src={serverUrl(f.photo)} size={46} />)}
            <span className="caught-spark"><Sparkles size={22} /></span>
          </span>
          <span className="row-main">
            <span className="caught-title">{t('dash_find_talent')}</span>
            <span className="row-sub">{t('dash_find_talent_sub')}</span>
          </span>
          <ChevronRight size={22} className="flip-rtl" />
        </Link>
      )}

      {others.length > 0 && <h4 className="section-label">{t('to_do')}</h4>}
      {others.map((x) => {
        const TodoIcon = TODO_ICON[x.kind];
        return (
        <Link key={x.kind + x.job_id} to={todoLink(x)} className={'todo-card ' + (x.kind === 'answers' || x.kind === 'filled' ? 'interview' : 'book')}>
          <span className="todo-icon"><TodoIcon size={22} /></span>
          <span className="row-main">
            <span className="row-title">{t(('dash_todo_' + x.kind) as Key).replace('{n}', String(x.count))}</span>
            <span className="row-sub">{x.job}</span>
          </span>
          <ChevronRight size={20} className="chev" />
        </Link>
        );
      })}

      {today.length > 0 && (
        <>
          <div className="section-head"><h3>{t('dash_today')}</h3><Link className="link" to="/employer/calendar">{t('see_all')}</Link></div>
          <div className="today-strip">
            {today.map((s) => (
              <Link key={s.id} className="today-chip" to={`/messages/${s.applicant_id}`}>
                <span className="today-time">{localTime(s.start, lang, { hour: '2-digit', minute: '2-digit' })}</span>
                <span className="today-who">{s.candidate}</span>
                <span className="today-job">{s.job}</span>
              </Link>
            ))}
          </div>
        </>
      )}

      <div className="week-strip">
        <Link className="week-tile" to={deckLink}>
          <Eye size={18} /><b>{d.stats.to_review}</b><span>{t('to_review')}</span>
        </Link>
        <Link className="week-tile" to="/employer/jobs">
          <ThumbsUp size={18} /><b>{d.week?.shortlisted ?? d.stats.shortlisted}</b><span>{t('dash_shortlisted_week')}</span>
        </Link>
        <Link className="week-tile" to="/employer/calendar">
          <CalendarCheck size={18} /><b>{d.stats.interviews}</b><span>{t('interviews')}</span>
        </Link>
        <div className="week-tile">
          <Trophy size={18} /><b>{d.stats.hired}</b><span>{t('hired_30d')}</span>
        </div>
      </div>
      <div className="spark-card">
        <div className="spark-text"><b>{total14}</b><span>{t('applicants_14d')}</span></div>
        <div className="spark-bars" aria-hidden>
          {d.chart.map((c) => <span key={c.day} className={c.count ? 'on' : ''} style={{ height: `${Math.max(8, (c.count / max) * 100)}%` }} />)}
        </div>
      </div>

      {!d.company.complete && (
        <Link to="/employer/company" className="todo-card book slim">
          <span className="todo-icon"><Sparkles size={20} /></span>
          <span className="row-main">
            <span className="row-title">{t('complete_company')}</span>
            <span className="row-sub">{t('complete_company_text')}</span>
          </span>
          <ChevronRight size={20} className="chev" />
        </Link>
      )}

      <div className="section-head"><h3>{t('dash_your_jobs')}</h3><Link className="link" to="/employer/jobs">{t('see_all')}</Link></div>
      <div className="job-carousel">
        {d.jobs.map((j) => {
          const f = j.funnel || { new: 0, shortlisted: 0, interview: 0, hired: 0 };
          const sum = Math.max(1, FUNNEL_KEYS.reduce((a, k) => a + f[k], 0));
          return (
            <Link key={j.id} className={'job-tile s-' + j.state} to={j.state === 'draft' ? `/employer/jobs/${j.id}/chat` : `/employer/jobs/${j.id}/pipeline`}>
              <span className="job-tile-cover" style={j.cover ? { backgroundImage: `url(${serverUrl(j.cover)})` } : undefined}>
                <span className={'job-tile-state ' + j.state}>{jobStateText(j.state)}</span>
                {!!j.new_today && <span className="job-tile-new">{t('new_today_n').replace('{n}', String(j.new_today))}</span>}
              </span>
              <span className="job-tile-body">
                <span className="job-tile-title">{j.title}</span>
                <span className="job-tile-sub">{t('n_applicants').replace('{n}', String(j.applicants))}{j.area ? ` · ${j.area}` : ''}</span>
                <span className="funnel-bar">
                  {FUNNEL_KEYS.map((k) => <span key={k} className={'f-' + k} style={{ flexGrow: f[k] || 0.0001, flexBasis: f[k] ? `${(f[k] / sum) * 100}%` : 0 }} />)}
                </span>
                <span className="funnel-legend">
                  {FUNNEL_KEYS.map((k) => <span key={k}><i className={'f-' + k} />{f[k]} {t(('funnel_' + k) as Key)}</span>)}
                </span>
              </span>
            </Link>
          );
        })}
        <Link className="job-tile add" to="/employer/jobs/new">
          <span className="job-add-plus"><Plus size={28} /></span>
          <span className="job-tile-title">{t('dash_post_cta')}</span>
        </Link>
      </div>

      {d.interviews.length > today.length && (
        <>
          <div className="section-head"><h3>{t('next_interviews')}</h3><Link className="link" to="/employer/calendar">{t('see_all')}</Link></div>
          <div className="list-card">
            {d.interviews.filter((s) => !today.includes(s)).map((s) => (
              <Link key={s.id} className="list-row" to={`/messages/${s.applicant_id}`}>
                <span className="row-icon good"><CalendarCheck size={19} /></span>
                <span className="row-main"><span className="row-title">{s.candidate}</span><span className="row-sub">{localTime(s.start, lang)} · {s.job}</span></span>
              </Link>
            ))}
          </div>
        </>
      )}
      {d.recent.length > 0 && <p className="muted small home-foot">{t('dash_last_applicant').replace('{when}', ago(d.recent[0].date, lang))}</p>}
    </div>
  );
}
