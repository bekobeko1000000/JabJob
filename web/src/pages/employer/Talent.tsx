import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bookmark, Check, Heart, Layers, RotateCcw, Send, SlidersHorizontal, Sparkles, Trash2, X } from 'lucide-react';
import { api, ApiError, serverUrl, type CandidateCard, type Job } from '../../api';
import { useAuth } from '../../auth';
import { Tag } from '../../components/Chips';
import VideoPlayer from '../../components/VideoPlayer';
import CandidateFacts from '../../components/CandidateFacts';
import { label, useI18n } from '../../i18n';
import { Avatar, EmptyState, PageSkeleton, useToast } from '../../components/ui';
import { activeCount, CandidateFilterFields, Sheet, type FilterValues } from '../../components/Filters';
import StoryBars from '../../components/StoryBars';
import { NextVideo, stories, StoryQuestion } from '../../components/stories';
import SearchPicker, { titleOptions } from '../../components/SearchPicker';

type Card = CandidateCard & { featured?: boolean; headline?: string; job?: string | null; job_id?: number | null; applicant_id?: number | null };

// Candidate database search as a swipe deck of Vesume videos: right = keep (or shortlist for a job and
// send the video questions at once), left = skip.
export default function Talent() {
  const { catalog } = useAuth();
  const { t } = useI18n();
  const toast = useToast();
  const [view, setView] = useState<'swipe' | 'saved'>('swipe');
  const [f, setF] = useState<FilterValues>({ role_id: '' });
  const [showFilters, setShowFilters] = useState(false);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [jobId, setJobId] = useState('');
  const [sendQ, setSendQ] = useState(true);
  const [hours, setHours] = useState(24);
  const [cards, setCards] = useState<Card[] | null>(null);
  const [total, setTotal] = useState(0);
  const [saved, setSaved] = useState<Card[] | null>(null);
  const [drag, setDrag] = useState(0);
  const [leaving, setLeaving] = useState<'left' | 'right' | null>(null);
  const [more, setMore] = useState(false);
  const [story, setStory] = useState(0);
  const startX = useRef<number | null>(null);
  const tapVideo = useRef(false); // a tap on the video plays/pauses it instead of opening details

  useEffect(() => {
    api<{ jobs: Job[] }>('/employer/jobs').then((o) => setJobs(o.jobs.filter((j) => j.state === 'published')));
  }, []);
  const job = jobs.find((j) => String(j.id) === jobId);

  const load = useCallback(async () => {
    const q = new URLSearchParams(Object.entries({ ...f, job_id: jobId }).filter(([, v]) => v) as [string, string][]);
    const out = await api<{ total: number; cards: Card[] }>('/employer/talent?' + q.toString());
    setCards(out.cards);
    setTotal(out.total);
  }, [f, jobId]);
  useEffect(() => { load(); }, [load]);
  const loadSaved = () => api<{ cards: Card[] }>('/employer/talent/saved').then((o) => setSaved(o.cards));
  useEffect(() => { if (view === 'saved') loadSaved(); }, [view]);

  const current = cards?.[0];
  const list = current ? stories(current) : [];
  useEffect(() => setStory(0), [current?.id]);
  const swipe = useCallback(async (direction: 'left' | 'right') => {
    if (!current || leaving) return;
    setLeaving(direction);
    try {
      const out = await api<{ questions_sent: boolean; applicant_id: number | null }>('/employer/talent/swipe', {
        candidate_id: current.id, direction, job_id: jobId ? +jobId : undefined, send_questions: sendQ, hours,
      });
      if (direction === 'right') {
        toast(out.questions_sent ? t('talent_questions_sent').replace('{name}', current.name)
          : out.applicant_id ? t('talent_shortlisted').replace('{name}', current.name) : t('talent_saved'), 'good');
      }
      setTimeout(() => {
        setCards((cs) => (cs || []).slice(1));
        setTotal((n) => n - 1);
        setLeaving(null); setDrag(0); setMore(false); setStory(0);
      }, 220);
    } catch (e) {
      toast((e as ApiError).message, 'bad');
      setLeaving(null); setDrag(0);
    }
  }, [current, leaving, jobId, sendQ, hours, t, toast]);
  const undo = async () => {
    try {
      const out = await api<{ candidate: Card }>('/employer/talent/undo', {});
      setCards((cs) => [out.candidate, ...(cs || [])]);
      setTotal((n) => n + 1);
    } catch (e) { toast((e as ApiError).message, 'bad'); }
  };
  useEffect(() => { if (cards && cards.length === 2 && total > 2) load(); }, [cards?.length]); // eslint-disable-line

  const onDown = (e: React.PointerEvent) => {
    if ((e.target as HTMLElement).closest('button, .more, .player[data-controls="1"]')) return;
    tapVideo.current = !!(e.target as HTMLElement).closest('.tap-play');
    startX.current = e.clientX;
  };
  const onMove = (e: React.PointerEvent) => startX.current !== null && setDrag(e.clientX - startX.current);
  const onUp = () => {
    if (startX.current === null) return;
    startX.current = null;
    if (drag > 110) swipe('right');
    else if (drag < -110) swipe('left');
    else { if (Math.abs(drag) < 5 && !tapVideo.current) setMore((m) => !m); setDrag(0); }
  };
  const offset = leaving === 'right' ? 600 : leaving === 'left' ? -600 : drag;

  if (!catalog) return <PageSkeleton />;
  const set = (k: string, v: string) => setF((x) => ({ ...x, [k]: v }));
  const nFilters = activeCount(f, ['role_id']);

  return (
    <div className={'page deck-page talent-page' + (view === 'swipe' ? ' swiping' : '')}>
      <div className="page-head">
        <h1 className="page-title">{t('find_talent')}</h1>
        <div className="segmented">
          <button className={view === 'swipe' ? 'on' : ''} onClick={() => setView('swipe')}><Layers size={15} /> {t('swipe')}</button>
          <button className={view === 'saved' ? 'on' : ''} onClick={() => setView('saved')}><Bookmark size={15} /> {t('saved_talent')}</button>
        </div>
        {view === 'swipe' && (
          <button className={'btn small-btn' + (nFilters ? ' soft' : '')} onClick={() => setShowFilters(true)}>
            <SlidersHorizontal size={15} /> {t('filters')}{nFilters ? ` · ${nFilters}` : ''}
          </button>
        )}
      </div>

      {view === 'saved' ? (
        !saved ? <PageSkeleton /> : saved.length === 0 ? (
          <EmptyState icon={<Bookmark size={34} />} title={t('saved_talent_empty')} text={t('saved_talent_empty_text')} />
        ) : (
          <div className="list-card">
            {saved.map((c) => (
              <div key={c.id} className="list-row rec-row">
                {c.vesume?.thumb_url ? <img className="rec-thumb" src={serverUrl(c.vesume.thumb_url)} alt="" /> : <Avatar name={c.name} size={44} />}
                <span className="row-main">
                  <span className="row-title">{c.name} {c.featured && <Sparkles size={14} className="featured-ico" />}</span>
                  <span className="row-sub">{c.job ? t('shortlisted_for').replace('{job}', c.job) : [c.roles?.[0], c.area].filter(Boolean).join(' · ')}</span>
                </span>
                {c.job_id && c.applicant_id
                  ? <Link className="btn small-btn soft" to={`/employer/jobs/${c.job_id}/pipeline`}>{t('pipeline')}</Link>
                  : <button className="icon-btn" aria-label={t('remove')} onClick={() => api(`/employer/talent/saved/${c.id}/remove`, {}).then(loadSaved)}><Trash2 size={17} /></button>}
              </div>
            ))}
          </div>
        )
      ) : (
        <>
          <div className="talent-bar">
            <SearchPicker name="role" title={t('pick_role')} placeholder={t('all_roles')} options={titleOptions(catalog)} categories={catalog.categories}
              value={f.role_id ? [+f.role_id] : []} onChange={(v) => set('role_id', v[0] ? String(v[0]) : '')} />
            <label className="screen-job"><span>{t('swipe_right_for')}</span>
              <select value={jobId} onChange={(e) => setJobId(e.target.value)}>
                <option value="">{t('just_save')}</option>
                {jobs.map((j) => <option key={j.id} value={j.id}>{t('shortlist_for_job').replace('{job}', j.title)}</option>)}
              </select>
            </label>
          </div>
          {job && (
            <div className="screen-opts">
              <label className="check"><input type="checkbox" checked={sendQ} onChange={(e) => setSendQ(e.target.checked)} /> {t('send_questions_now')}</label>
              {sendQ && (
                <select value={hours} onChange={(e) => setHours(+e.target.value)} aria-label={t('answer_within')}>
                  <option value={2}>{t('answer_2h')}</option>
                  <option value={24}>{t('answer_24h')}</option>
                  <option value={72}>{t('answer_72h')}</option>
                </select>
              )}
            </div>
          )}
          <Sheet open={showFilters} title={t('filters')} count={total} onClose={() => setShowFilters(false)} onReset={() => setF({ role_id: f.role_id })}>
            <label className="field-label">{t('job_types')}</label>
            <select value={f.availability || ''} onChange={(e) => set('availability', e.target.value)}>
              <option value="">{t('any')}</option>
              {catalog.availability.map((a) => <option key={a} value={a}>{label(a)}</option>)}
            </select>
            <CandidateFilterFields f={f} set={set} catalog={catalog} />
          </Sheet>
          <div className="muted small">{t('talent_count').replace('{n}', String(Math.max(0, total)))}</div>
          <div className="deck">
            {cards && !current && <div className="card center muted">{t('no_more')}</div>}
            {!cards && <PageSkeleton cards={1} />}
            {(cards || []).slice(0, 2).reverse().map((c) => {
              const top = c.id === current?.id;
              const s = top ? list[Math.min(story, list.length - 1)] : stories(c)[0];
              return (
                <div key={c.id} className={'swipe-card' + (top ? ' top' : ' under')}
                  style={top ? { transform: `translateX(${offset}px) rotate(${offset / 25}deg)`, transition: startX.current === null ? 'transform .22s' : 'none' } : undefined}
                  onPointerDown={top ? onDown : undefined} onPointerMove={top ? onMove : undefined}
                  onPointerUp={top ? onUp : undefined} onPointerCancel={top ? onUp : undefined}>
                  {top && drag > 40 && <div className="stamp yes">{jobId ? t('stamp_shortlist') : t('stamp_keep')}</div>}
                  {top && drag < -40 && <div className="stamp no">{t('stamp_skip')}</div>}
                  {c.featured && <span className="featured-badge"><Sparkles size={13} /> {t('featured')}</span>}
                  {top && list.length > 1 && <StoryBars count={list.length} index={story} />}
                  <div className="card-badges">
                    <StoryQuestion story={s} />
                    {s && (s.question || list.length > 1) && <span className="story-label">{s.label}</span>}
                  </div>
                  <VideoPlayer key={s?.video.id || 0} videoId={s?.video.id} src={s?.video.play_url || null} poster={s?.video.thumb_url} vtt={s?.video.captions_vtt} processing={s?.video.processing} stamp={s?.question ? null : s?.video.created} autoPlay={top} loop controls={more} className="deck-video" />
                  <div className="card-info">
                    {top && <NextVideo index={story} count={list.length} onNext={() => setStory((n) => (n + 1) % list.length)} />}
                    {c.applied_job ? (
                      <div className="card-kicker">{t('applied_for')} <bdi>{c.applied_job.title}</bdi></div>
                    ) : c.roles?.[0] && <div className="card-kicker">{c.roles.slice(0, 2).join(' · ')}</div>}
                    <div className="row between">
                      <strong className="card-name">{c.name}</strong>
                      {c.match && <span className="match">{c.match.score}</span>}
                    </div>
                    {c.headline && <div className="small">{c.headline}</div>}
                    {c.area && <div className="small">{c.area}</div>}
                    <div className="tags">
                      {c.languages.map((l) => <Tag key={l.code} tone="good">{l.name} {label(l.level)}</Tag>)}
                    </div>
                    {more && (
                      <div className="more">
                        {c.skills.length > 0 && <div className="tags">{c.skills.map((s) => <Tag key={s}>{s}</Tag>)}</div>}
                        <div className="small">{label(c.availability)} · {label(c.experience)}</div>
                        <CandidateFacts c={c} />
                        {c.vesume?.transcript && <p className="small transcript">{c.vesume.transcript}</p>}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
          <div className="deck-actions" dir="ltr">
            <button className="round no" onClick={() => swipe('left')} disabled={!current} aria-label={t('skip')}><X size={28} /></button>
            <button className="round undo" onClick={undo} aria-label={t('undo')}><RotateCcw size={20} /></button>
            <button className="round yes" onClick={() => swipe('right')} disabled={!current} aria-label={t('keep')}>
              {jobId ? (sendQ ? <Send size={24} /> : <Check size={28} />) : <Heart size={26} />}
            </button>
          </div>
        </>
      )}
    </div>
  );
}
