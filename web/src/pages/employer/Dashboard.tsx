import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BadgeCheck, Briefcase, CalendarCheck, ChevronRight, Eye, FileEdit, Plus, Sparkles, Users, Video } from 'lucide-react';
import { api, serverUrl } from '../../api';
import { useAuth } from '../../auth';
import { useI18n, type Key } from '../../i18n';
import { Avatar, PageSkeleton, ago, localTime } from '../../components/ui';

interface Dash {
  company: { name: string; logo: string | null; verified: boolean; slug: string; complete: boolean };
  stats: { open_jobs: number; new_applicants: number; to_review: number; shortlisted: number; interviews: number; hired: number };
  todo: { kind: 'review' | 'answers' | 'draft'; job_id: number; job: string; count: number }[];
  interviews: { id: number; start: string; job: string; candidate: string; applicant_id: number; mode: string }[];
  recent: { id: number; name: string; photo: string | null; status: string; job: string; job_id: number; date: string; match_score: number }[];
  chart: { day: string; count: number }[];
  jobs: { id: number; title: string; state: string; applicants: number }[];
  review_faces?: { name: string; photo: string | null }[];
}

export default function EmployerDashboard() {
  const { me } = useAuth();
  const { t, lang } = useI18n();
  const [d, setD] = useState<Dash | null>(null);
  useEffect(() => { api<Dash>('/employer/dashboard').then(setD); }, []);
  if (!d) return <PageSkeleton />;
  const max = Math.max(1, ...d.chart.map((c) => c.count));
  const todoText = (x: Dash['todo'][0]) =>
    t(('dash_todo_' + x.kind) as Key).replace('{n}', String(x.count));
  const todoLink = (x: Dash['todo'][0]) =>
    x.kind === 'review' ? `/employer/jobs/${x.job_id}/deck` : x.kind === 'answers' ? `/employer/jobs/${x.job_id}/shortlist` : `/employer/jobs/${x.job_id}/chat`;
  const firstOf = (k: Dash['todo'][0]['kind']) => d.todo.find((x) => x.kind === k);
  const reviewLink = firstOf('review') ? todoLink(firstOf('review')!) : '/employer/talent';
  const answersLink = firstOf('answers') ? todoLink(firstOf('answers')!) : '/employer/jobs';
  const hour = new Date().getHours();
  const greet = t(hour < 12 ? 'good_morning' : hour < 18 ? 'good_afternoon' : 'good_evening');
  const first = (me?.name || '').split(' ')[0];
  return (
    <div className="page dashboard">
      <div className="greet">
        <div className="studio-kicker">
          <span>{d.company.name} {d.company.verified && <BadgeCheck size={14} className="verified" />}</span>
          <Avatar name={d.company.name} src={serverUrl(d.company.logo)} size={30} />
        </div>
        <h1 className="studio-title">{greet}<br /><i>{first}</i></h1>
      </div>
      {d.stats.to_review > 0 && (
        <Link className="review-hero" to={reviewLink}>
          <span className="faces">
            {(d.review_faces || []).map((f, i) => <Avatar key={i} name={f.name} src={serverUrl(f.photo)} size={40} />)}
          </span>
          <span className="row-main">
            <span className="review-hero-title">{t('review_n_new').replace('{n}', String(d.stats.to_review))}</span>
            <span className="row-sub">{firstOf('review')?.job}{d.todo.filter((x) => x.kind === 'review').length > 1 ? ` +${d.todo.filter((x) => x.kind === 'review').length - 1}` : ''}</span>
          </span>
          <span className="review-hero-go"><ChevronRight size={22} className="flip-rtl" /></span>
        </Link>
      )}
      {!d.company.complete && (
        <Link to="/employer/company" className="todo-card book">
          <span className="todo-icon"><Sparkles size={22} /></span>
          <span className="row-main">
            <span className="row-title">{t('complete_company')}</span>
            <span className="row-sub">{t('complete_company_text')}</span>
          </span>
          <ChevronRight size={20} className="chev" />
        </Link>
      )}

      <div className="bento">
        <Link className="tile" to={reviewLink}>
          <span className="tile-label">{t('to_review')}</span>
          <span className="tile-num">{d.stats.to_review}</span>
          <span className="tile-sub"><Eye size={14} /> {t('swipe_now')} <ChevronRight size={14} className="flip-rtl" /></span>
        </Link>
        <Link className="tile cobalt" to={answersLink}>
          <span className="tile-label">{t('in_progress')}</span>
          <span className="tile-num">{String(d.stats.shortlisted).padStart(2, '0')}</span>
          <span className="tile-sub"><Video size={14} /> {t('new_this_week')}: {d.stats.new_applicants}</span>
        </Link>
      </div>
      <div className="mini-stats">
        <Link to="/employer/jobs"><b>{d.stats.open_jobs}</b><span>{t('open_jobs')}</span></Link>
        <Link to="/employer/calendar"><b>{d.stats.interviews}</b><span>{t('interviews')}</span></Link>
        <div><b>{d.stats.hired}</b><span>{t('hired_30d')}</span></div>
        <Link to="/employer/talent"><b><Users size={22} /></b><span>{t('tab_talent')}</span></Link>
      </div>
      <Link className="btn primary block big" to="/employer/jobs/new"><Plus size={18} /> {t('new_job')}</Link>

      {d.todo.length > 0 && <h4 className="section-label">{t('to_do')}</h4>}
      {d.todo.map((x) => (
        <Link key={x.kind + x.job_id} to={todoLink(x)} className={'todo-card ' + (x.kind === 'review' ? 'answer' : x.kind === 'answers' ? 'interview' : 'book')}>
          <span className="todo-icon">{x.kind === 'review' ? <Eye size={22} /> : x.kind === 'answers' ? <Video size={22} /> : <FileEdit size={22} />}</span>
          <span className="row-main">
            <span className="row-title">{todoText(x)}</span>
            <span className="row-sub">{x.job}</span>
          </span>
          <ChevronRight size={20} className="chev" />
        </Link>
      ))}

      <div className="card chart-card">
        <div className="row between"><strong>{t('applicants_14d')}</strong><span className="muted small">{d.chart.reduce((a, c) => a + c.count, 0)}</span></div>
        <div className="bars">
          {d.chart.map((c) => (
            <span key={c.day} className="bar" title={`${c.day}: ${c.count}`}>
              <span style={{ height: `${Math.max(4, (c.count / max) * 100)}%` }} className={c.count ? 'on' : ''} />
            </span>
          ))}
        </div>
      </div>

      {d.interviews.length > 0 && (
        <>
          <div className="section-head"><h3>{t('next_interviews')}</h3><Link className="link" to="/employer/calendar">{t('see_all')}</Link></div>
          <div className="list-card">
            {d.interviews.map((s) => (
              <Link key={s.id} className="list-row" to={`/messages/${s.applicant_id}`}>
                <span className="row-icon good"><CalendarCheck size={19} /></span>
                <span className="row-main"><span className="row-title">{s.candidate}</span><span className="row-sub">{localTime(s.start, lang)} · {s.job}</span></span>
              </Link>
            ))}
          </div>
        </>
      )}

      <div className="section-head"><h3>{t('my_jobs')}</h3><Link className="link" to="/employer/jobs">{t('see_all')}</Link></div>
      {d.jobs.length === 0 ? (
        <Link to="/employer/jobs/new" className="banner">{t('first_job_banner')}</Link>
      ) : (
        <div className="list-card">
          {d.jobs.map((j) => (
            <Link key={j.id} className="list-row" to={j.state === 'draft' ? `/employer/jobs/${j.id}/chat` : `/employer/jobs/${j.id}/pipeline`}>
              <span className={'row-icon ' + (j.state === 'published' ? 'brand' : 'muted')}><Briefcase size={19} /></span>
              <span className="row-main"><span className="row-title">{j.title}</span>
                <span className="row-sub">{j.state === 'published' ? t('job_open') : j.state === 'draft' ? t('job_draft') : t('job_closed_tag')} · {t('n_applicants').replace('{n}', String(j.applicants))}</span></span>
              <ChevronRight size={18} className="chev" />
            </Link>
          ))}
        </div>
      )}

      {d.recent.length > 0 && (
        <>
          <div className="section-head"><h3>{t('recent_applicants')}</h3></div>
          <div className="list-card">
            {d.recent.map((r) => (
              <Link key={r.id} className="list-row" to={`/employer/jobs/${r.job_id}/pipeline`}>
                <Avatar name={r.name} src={serverUrl(r.photo)} size={38} />
                <span className="row-main"><span className="row-title">{r.name}</span><span className="row-sub">{r.job} · {ago(r.date, lang)}</span></span>
                <span className={`status s-${r.status}`}>{t(`status_${r.status}` as Key)}</span>
              </Link>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
