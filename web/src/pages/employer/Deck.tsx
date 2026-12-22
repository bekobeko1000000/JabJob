import ErrorNote from '../../components/ErrorNote';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ChevronLeft, Check, Info, RotateCcw, SlidersHorizontal, Star, Users, X } from 'lucide-react';
import { api, serverUrl, type CandidateCard, type Job, type Level, type Video } from '../../api';
import { useAuth } from '../../auth';
import { Tag } from '../../components/Chips';
import HintBox from '../../components/HintBox';
import VideoPlayer from '../../components/VideoPlayer';
import CandidateFacts from '../../components/CandidateFacts';
import { activeCount, CandidateFilterFields, Sheet, type FilterValues } from '../../components/Filters';
import { label, useI18n, tr } from '../../i18n';
import ReportButton from '../../components/ReportButton';
import { Avatar, PageSkeleton } from '../../components/ui';
import { haptic } from '../../theme';
import StoryBars from '../../components/StoryBars';
import { PendingBanner } from './JobDetails';
import MatchScreen from '../../components/MatchScreen';

interface Filters {
  extra?: FilterValues;
  languages: { code: string; min_level: Level }[];
  area_id: number | null;
  radius_km: number;
  availability: string | null;
  max_pay: number | null;
  strict_role: boolean;
  gender?: string | null;
}

type Dir = 'left' | 'right' | 'invite';
type Card = CandidateCard & { super?: boolean; invited?: boolean; answers?: (Video & { question?: string })[] };

/** The stories on a card: the Vesume, then proof clips, then answers to this job's questions. */
function stories(c: Card): { video: Video; label: string }[] {
  const out: { video: Video; label: string }[] = [];
  if (c.vesume) out.push({ video: c.vesume, label: tr('story_vesume') });
  (c.clips || []).forEach((v) => out.push({ video: v, label: v.clip?.label || tr('story_clip') }));
  (c.answers || []).forEach((v) => out.push({ video: v, label: `${tr('story_answer')}: ${v.question || ''}`.trim() }));
  return out;
}

const HELP_KEY = 'jj-deck-help-seen';

// Screens E3 (filters, in a sheet) and E4 (full-screen swipe deck): right = shortlist,
// left = pass, up or star = invite to apply, tap the sides to step through the stories.
export default function Deck() {
  const { id } = useParams();
  const { catalog, me } = useAuth();
  const { t } = useI18n();
  const nav = useNavigate();
  const [job, setJob] = useState<Job | null>(null);
  const [filters, setFilters] = useState<Filters | null>(null);
  const [showFilters, setShowFilters] = useState(false);
  const [moreF, setMoreF] = useState(false);
  const [cards, setCards] = useState<Card[]>([]);
  const [total, setTotal] = useState(0);
  const [info, setInfo] = useState(false);
  const [story, setStory] = useState(0);
  const [drag, setDrag] = useState({ x: 0, y: 0 });
  const [leaving, setLeaving] = useState<Dir | null>(null);
  const [error, setError] = useState('');
  const [reviewed, setReviewed] = useState(0);
  const [match, setMatch] = useState<Card | null>(null);
  const [matchAnswered, setMatchAnswered] = useState(false);
  const [help, setHelp] = useState(() => !localStorage.getItem(HELP_KEY));
  const start = useRef<{ x: number; y: number } | null>(null);
  const cardRef = useRef<HTMLDivElement>(null);
  const tapVideo = useRef(false);

  useEffect(() => {
    api<{ job: Job }>(`/employer/jobs/${id}`).then((o) => {
      const j = o.job;
      setJob(j);
      setFilters({
        languages: j.languages.map((l) => ({ code: l.code, min_level: l.min_level })),
        area_id: j.area?.id || null,
        radius_km: j.radius_km || 15,
        availability: (j.availability as string) || null,
        max_pay: j.pay.max || null,
        strict_role: false,
        ...(j.is_casting && j.casting_approved ? { gender: (j.casting?.gender as string) || null } : {}),
      });
    });
  }, [id]);

  const fetchDeck = useCallback(async () => {
    if (!filters) return;
    try {
      const out = await api<{ total: number; cards: Card[] }>(`/employer/jobs/${id}/deck`, { filters, limit: 20 });
      setCards(out.cards);
      setTotal(out.total);
      setStory(0);
    } catch (e: any) {
      setError(e.message);
    }
  }, [filters, id]);
  useEffect(() => {
    fetchDeck();
  }, [fetchDeck]);

  const current = cards[0];
  const swipe = useCallback(async (direction: Dir) => {
    if (!current || leaving) return;
    haptic(direction === 'invite' ? 20 : 12);
    setLeaving(direction);
    try {
      const out = await api<{ match?: boolean; answered?: boolean }>(`/employer/jobs/${id}/swipe`, { candidate_id: current.id, direction });
      setReviewed((n) => n + 1);
      if (out.match) {
        setMatch(current);
        setMatchAnswered(!!out.answered);
      }
      setTimeout(() => {
        setCards((cs) => cs.slice(1));
        setTotal((n) => n - 1);
        setLeaving(null);
        setDrag({ x: 0, y: 0 });
        setInfo(false);
        setStory(0);
      }, 240);
    } catch (e: any) {
      setError(e.message);
      setLeaving(null);
      setDrag({ x: 0, y: 0 });
    }
  }, [current, id, leaving]);

  const undo = async () => {
    try {
      setError('');
      const out = await api<{ candidate: Card }>(`/employer/jobs/${id}/undo`, {});
      setCards((cs) => [out.candidate, ...cs]);
      setTotal((n) => n + 1);
      setReviewed((n) => Math.max(0, n - 1));
      setStory(0);
    } catch (e: any) {
      setError(e.message);
    }
  };

  useEffect(() => {
    if (cards.length === 3) fetchDeck();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cards.length]);

  const list = current ? stories(current) : [];
  const step = (n: number) => setStory((s) => Math.min(Math.max(0, s + n), Math.max(0, list.length - 1)));

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).tagName === 'INPUT' || (e.target as HTMLElement).tagName === 'SELECT') return;
      if (e.key === 'ArrowRight') swipe('right');
      if (e.key === 'ArrowLeft') swipe('left');
      if (e.key === 'ArrowUp') swipe('invite');
      if (e.key === ' ') { e.preventDefault(); setStory((s) => (s + 1) % Math.max(1, list.length)); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [swipe, list.length]);

  if (!job || !filters || !catalog) return <PageSkeleton />;
  if (job.state === 'pending') return <div className="page narrow-page"><PendingBanner check={job.company_check} /></div>;
  if (job.state === 'draft')
    return <div className="card narrow">{tr('publish_first')} <Link to={`/employer/jobs/${job.id}/chat`}>{tr('open_job_chat')}</Link></div>;

  const setLevel = (code: string, level: Level | '') => {
    const rest = filters.languages.filter((l) => l.code !== code);
    setFilters({ ...filters, languages: level ? [...rest, { code, min_level: level }] : rest });
  };

  const onDown = (e: React.PointerEvent) => {
    if ((e.target as HTMLElement).closest('button, a, .player[data-controls="1"]')) return;
    tapVideo.current = !!(e.target as HTMLElement).closest('.tap-play');
    start.current = { x: e.clientX, y: e.clientY };
  };
  const onMove = (e: React.PointerEvent) => start.current && setDrag({ x: e.clientX - start.current.x, y: e.clientY - start.current.y });
  const onUp = (e: React.PointerEvent) => {
    if (!start.current) return;
    start.current = null;
    if (drag.x > 110) return swipe('right');
    if (drag.x < -110) return swipe('left');
    if (drag.y < -130 && Math.abs(drag.x) < 80) return swipe('invite');
    if (Math.abs(drag.x) < 6 && Math.abs(drag.y) < 6) {
      // tap: left or right edge steps through the stories, the middle plays the video
      // (a tap on it) or opens the profile (a tap below it)
      const box = cardRef.current?.getBoundingClientRect();
      if (box) {
        const f = (e.clientX - box.left) / box.width;
        const rtl = document.documentElement.dir === 'rtl';
        if (f < 0.3) step(rtl ? 1 : -1);
        else if (f > 0.7) step(rtl ? -1 : 1);
        else if (!tapVideo.current && e.clientY - box.top > box.height * 0.55) setInfo(true);
      }
    }
    setDrag({ x: 0, y: 0 });
  };

  const off = leaving === 'right' ? { x: 700, y: 0 } : leaving === 'left' ? { x: -700, y: 0 } : leaving === 'invite' ? { x: 0, y: -900 } : drag;
  const filterCount = activeCount(filters.extra || {});
  const closeHelp = () => { localStorage.setItem(HELP_KEY, '1'); setHelp(false); };
  const shown = list[Math.min(story, Math.max(0, list.length - 1))];

  return (
    <div className="page deck-page full">
      <div className="deck-top">
        <Link to={`/employer/jobs/${job.id}`} className="btn icon-only" aria-label={t('back')}><ChevronLeft size={20} className="flip-rtl" /></Link>
        <div className="row-main">
          <span className="studio-kicker">{tr('deck_progress').replace('{total}', String(total)).replace('{reviewed}', String(reviewed))}</span>
          <Link to={`/employer/jobs/${job.id}`} className="deck-job">{job.title}</Link>
        </div>
        <button className="btn icon-only filter-btn" onClick={() => setShowFilters(true)} aria-label={t('filters')}>
          <SlidersHorizontal size={18} />{filterCount > 0 && <span className="dot-badge">{filterCount}</span>}
        </button>
        <Link className="btn icon-only" to={`/employer/jobs/${job.id}/shortlist`} aria-label={t('shortlist')}><Users size={18} /></Link>
      </div>

      <Sheet open={showFilters} title={t('filters')} count={total} onClose={() => setShowFilters(false)}
        onReset={() => setFilters({ ...filters, extra: {}, area_id: null, availability: null, max_pay: null, strict_role: false })}>
        <div className="deck-filter-list">
          {catalog.languages.slice(0, 4).map((l) => (
            <label key={l.code}>{l.name} · {tr('at_least')}
              <select value={filters.languages.find((x) => x.code === l.code)?.min_level || ''} onChange={(e) => setLevel(l.code, e.target.value as Level)}>
                <option value="">{tr('any')}</option>
                {catalog.levels.map((lv) => <option key={lv} value={lv}>{label(lv)}</option>)}
              </select>
            </label>
          ))}
          <label>{t('area')}
            <select value={filters.area_id || ''} onChange={(e) => setFilters({ ...filters, area_id: +e.target.value || null })}>
              <option value="">{tr('anywhere')}</option>
              {catalog.areas.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
          </label>
          <label>{tr('within_km')}
            <input type="number" min={1} value={filters.radius_km} onChange={(e) => setFilters({ ...filters, radius_km: +e.target.value || 15 })} />
          </label>
          <label>{t('availability')}
            <select value={filters.availability || ''} onChange={(e) => setFilters({ ...filters, availability: e.target.value || null })}>
              <option value="">{tr('any')}</option>
              {catalog.availability.map((a) => <option key={a} value={a}>{label(a)}</option>)}
            </select>
          </label>
          <label>{t('max_pay')}
            <input type="number" min={0} value={filters.max_pay || ''} onChange={(e) => setFilters({ ...filters, max_pay: +e.target.value || null })} />
          </label>
          <label className="check"><input type="checkbox" checked={filters.strict_role} onChange={(e) => setFilters({ ...filters, strict_role: e.target.checked })} /> {tr('only_picked_role')}</label>
          {'gender' in filters && (
            <label>{tr('gender_casting')}
              <select value={filters.gender || ''} onChange={(e) => setFilters({ ...filters, gender: e.target.value || null })}>
                <option value="">{tr('any')}</option><option value="female">{tr('female')}</option><option value="male">{tr('male')}</option>
              </select>
            </label>
          )}
          <button type="button" className="btn soft small-btn" onClick={() => setMoreF(true)}>
            <SlidersHorizontal size={14} /> {t('more_filters')}{filterCount ? ` · ${filterCount}` : ''}
          </button>
        </div>
      </Sheet>
      <Sheet open={moreF} title={t('more_filters')} count={total} onClose={() => setMoreF(false)} onReset={() => setFilters({ ...filters, extra: {} })}>
        <CandidateFilterFields f={filters.extra || {}} set={(k, v) => setFilters((x) => x && ({ ...x, extra: { ...(x.extra || {}), [k]: v } }))} catalog={catalog} />
      </Sheet>

      <div className="deck">
        {!current && (
          <div className="deck-empty">
            <strong>{t('no_more')}</strong>
            <span className="muted small">{tr('deck_empty_hint')}</span>
            {reviewed > 0 && <button className="btn" onClick={undo}><RotateCcw size={16} /> {t('undo')}</button>}
            <button className="btn soft" onClick={() => setShowFilters(true)}><SlidersHorizontal size={16} /> {t('filters')}</button>
          </div>
        )}
        {cards.slice(0, 2).reverse().map((c) => {
          const top = c.id === current?.id;
          const s = top ? shown : stories(c)[0];
          return (
            <div
              key={c.id}
              ref={top ? cardRef : undefined}
              className={'swipe-card' + (top ? ' top' : ' under')}
              style={top ? { transform: `translate(${off.x}px, ${Math.min(0, off.y)}px) rotate(${off.x / 25}deg)`, transition: start.current === null ? 'transform .24s' : 'none' } : undefined}
              onPointerDown={top ? onDown : undefined}
              onPointerMove={top ? onMove : undefined}
              onPointerUp={top ? onUp : undefined}
              onPointerCancel={top ? onUp : undefined}
            >
              {top && list.length > 1 && <StoryBars count={list.length} index={story} />}
              {top && drag.x > 40 && <div className="stamp yes">{tr('stamp_yes')}</div>}
              {top && drag.x < -40 && <div className="stamp no">{tr('stamp_no')}</div>}
              {top && drag.y < -60 && Math.abs(drag.x) < 60 && <div className="stamp star">{c.applied ? tr('stamp_yes') : tr('stamp_invite')}</div>}
              <VideoPlayer key={s?.video.id || 0} src={s?.video.play_url || null} poster={s?.video.thumb_url} vtt={s?.video.captions_vtt} processing={s?.video.processing}
                stamp={s?.video.created} autoPlay={top} muted loop controls={false} className="deck-video" />
              <div className="card-badges">
                {s && list.length > 1 && <span className="story-label">{s.label}</span>}
                {c.super && <span className="badge-super"><Star size={13} fill="currentColor" /> {tr('super_applied')}</span>}
                {c.invited && <span className="badge-soft">{tr('invited_already')}</span>}
              </div>
              <div className="card-info">
                <div className="card-kicker">{c.applied ? tr('from_applied').replace(/^[\s·,-]+/, '') : tr('from_search').replace(/^[\s·,-]+/, '')}</div>
                <div className="row between">
                  <strong className="card-name">{c.name}</strong>
                  {c.match && <span className="match" title={tr('pct_match').replace('{n}', String(c.match.score))}>{c.match.score}</span>}
                </div>
                <div className="small">{[c.headline, c.area].filter(Boolean).join(' · ')}</div>
                <div className="tags">
                  {c.languages.slice(0, 3).map((l) => <Tag key={l.code} tone="good">{l.name} {label(l.level)}</Tag>)}
                </div>
              </div>
            </div>
          );
        })}
        {current && (
          <div className="deck-actions float" dir="ltr">
            <button className="round undo" onClick={undo} aria-label={t('undo')} title={t('undo')}><RotateCcw size={20} /></button>
            <button className="round no" onClick={() => swipe('left')} aria-label={t('reject')} title={t('reject')}><X size={30} /></button>
            <button className="round star" onClick={() => swipe('invite')} aria-label={current.applied ? t('shortlist_btn') : tr('invite_to_apply')}
              title={current.applied ? t('shortlist_btn') : tr('invite_to_apply')}><Star size={22} fill="currentColor" /></button>
            <button className="round yes" onClick={() => swipe('right')} aria-label={t('shortlist_btn')} title={t('shortlist_btn')}><Check size={32} /></button>
            <button className="round small" onClick={() => setInfo(true)} aria-label={tr('see_profile')} title={tr('see_profile')}><Info size={20} /></button>
          </div>
        )}
      </div>

      {current && (
        <Sheet open={info} title={current.name} onClose={() => setInfo(false)} footer={false}>
          <div className="deck-profile">
            {current.headline && <p>{current.headline}</p>}
            <div className="tags">
              {current.languages.map((l) => <Tag key={l.code} tone="good">{l.name} {label(l.level)}{l.heard ? ` (${tr('heard')}: ${label(l.heard)})` : ''}</Tag>)}
            </div>
            {current.skills.length > 0 && <div className="tags">{current.skills.map((s) => <Tag key={s}>{s}</Tag>)}</div>}
            <div className="small">
              {label(current.availability)} · {label(current.experience)}
              {current.pay && (current.pay.min || current.pay.max) ? ` · ${current.pay.min || ''}–${current.pay.max || ''} ${current.pay.currency} ${label(current.pay.period)}` : ''}
            </div>
            <CandidateFacts c={current} />
            {current.match && current.match.reasons.length > 0 && <div className="small muted">{tr('why')}: {current.match.reasons.join(' · ')}</div>}
            {current.casting && <div className="small muted">{tr('casting_details')}: {Object.entries(current.casting).filter(([, v]) => v).map(([k, v]) => `${k.replace('_', ' ')} ${v}`).join(' · ')}</div>}
            {current.vesume && <HintBox video={current.vesume} compact />}
            {current.vesume?.transcript && <p className="small transcript">{current.vesume.transcript}</p>}
            {list.length > 1 && (
              <div className="story-list">
                {list.map((x, i) => (
                  <button key={x.video.id} className={'chip' + (i === story ? ' on' : '')} onClick={() => { setStory(i); setInfo(false); }}>{x.label}</button>
                ))}
              </div>
            )}
            {current.vesume && <ReportButton videoId={current.vesume.id} />}
            <p className="muted small">{t('hint_note')}</p>
          </div>
        </Sheet>
      )}

      {help && current && (
        <div className="deck-help" onClick={closeHelp} role="dialog" aria-label={tr('deck_help_title')}>
          <div className="deck-help-card" onClick={(e) => e.stopPropagation()}>
            <strong className="studio-title small-title">{tr('deck_help_title')}</strong>
            <ul>
              <li><Check size={16} /> {tr('deck_help_right')}</li>
              <li><X size={16} /> {tr('deck_help_left')}</li>
              <li><Star size={16} /> {tr('deck_help_star')}</li>
              <li><Info size={16} /> {tr('deck_help_tap')}</li>
            </ul>
            <button className="btn primary block" onClick={closeHelp}>{tr('got_it')}</button>
          </div>
        </div>
      )}

      {match && (
        <MatchScreen
          left={<Avatar name={me?.company?.name || job.employer || ''} size={96} />}
          right={match.vesume?.thumb_url ? <img src={serverUrl(match.vesume.thumb_url)} alt="" className="match-face" /> : <Avatar name={match.name} size={96} />}
          text={tr('match_employer').replace('{name}', match.name)}
          primary={matchAnswered
            ? { label: tr('compare'), onClick: () => nav(`/employer/jobs/${job.id}/shortlist?tab=answered`) }
            : { label: tr('match_next_employer'), onClick: () => nav(`/employer/jobs/${job.id}/shortlist`) }}
          secondary={{ label: tr('keep_swiping'), onClick: () => setMatch(null) }}
        />
      )}
      <ErrorNote error={error} />
    </div>
  );
}
