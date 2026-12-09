import ErrorNote from '../../components/ErrorNote';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api, type CandidateCard, type Job, type Level } from '../../api';
import { useAuth } from '../../auth';
import { Tag } from '../../components/Chips';
import HintBox from '../../components/HintBox';
import VideoPlayer from '../../components/VideoPlayer';
import CandidateFacts from '../../components/CandidateFacts';
import { activeCount, CandidateFilterFields, Sheet, type FilterValues } from '../../components/Filters';
import { label, useI18n, tr } from '../../i18n';
import ReportButton from '../../components/ReportButton';
import { PageSkeleton } from '../../components/ui';
import { ChevronLeft, Check, RotateCcw, SlidersHorizontal, Star, X } from 'lucide-react';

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

// Screens E3 (basic filters) and E4 (swipe deck): right = shortlist,
// left = reject, tap = more, undo for the last swipe.
export default function Deck() {
  const { id } = useParams();
  const { catalog } = useAuth();
  const { t } = useI18n();
  const [job, setJob] = useState<Job | null>(null);
  const [filters, setFilters] = useState<Filters | null>(null);
  const [showFilters, setShowFilters] = useState(false);
  const [moreF, setMoreF] = useState(false);
  const [cards, setCards] = useState<CandidateCard[]>([]);
  const [total, setTotal] = useState(0);
  const [more, setMore] = useState(false);
  const [drag, setDrag] = useState(0);
  const [leaving, setLeaving] = useState<'left' | 'right' | null>(null);
  const [error, setError] = useState('');
  const [reviewed, setReviewed] = useState(0);
  const startX = useRef<number | null>(null);
  const tapVideo = useRef(false); // a tap on the video plays/pauses it instead of opening details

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
      const out = await api<{ total: number; cards: CandidateCard[] }>(`/employer/jobs/${id}/deck`, { filters, limit: 20 });
      setCards(out.cards);
      setTotal(out.total);
    } catch (e: any) {
      setError(e.message);
    }
  }, [filters, id]);
  useEffect(() => {
    fetchDeck();
  }, [fetchDeck]);

  const current = cards[0];
  const swipe = useCallback(async (direction: 'left' | 'right') => {
    if (!current || leaving) return;
    setLeaving(direction);
    try {
      await api(`/employer/jobs/${id}/swipe`, { candidate_id: current.id, direction });
      setReviewed((n) => n + 1);
      setTimeout(() => {
        setCards((cs) => cs.slice(1));
        setTotal((n) => n - 1);
        setLeaving(null);
        setDrag(0);
        setMore(false);
      }, 220);
    } catch (e: any) {
      setError(e.message);
      setLeaving(null);
      setDrag(0);
    }
  }, [current, id, leaving]);

  const undo = async () => {
    try {
      const out = await api<{ candidate: CandidateCard }>(`/employer/jobs/${id}/undo`, {});
      setCards((cs) => [out.candidate, ...cs]);
      setTotal((n) => n + 1);
      setReviewed((n) => Math.max(0, n - 1));
    } catch (e: any) {
      setError(e.message);
    }
  };

  useEffect(() => {
    if (cards.length === 3) fetchDeck();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cards.length]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).tagName === 'INPUT') return;
      if (e.key === 'ArrowRight') swipe('right');
      if (e.key === 'ArrowLeft') swipe('left');
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [swipe]);

  if (!job || !filters || !catalog) return <PageSkeleton />;
  if (job.state !== 'published')
    return <div className="card narrow">{tr('publish_first')} <Link to={`/employer/jobs/${job.id}/chat`}>{tr('open_job_chat')}</Link></div>;

  const setLevel = (code: string, level: Level | '') => {
    const rest = filters.languages.filter((l) => l.code !== code);
    setFilters({ ...filters, languages: level ? [...rest, { code, min_level: level }] : rest });
  };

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
    else {
      if (Math.abs(drag) < 5 && !tapVideo.current) setMore((m) => !m);
      setDrag(0);
    }
  };

  const offset = leaving === 'right' ? 600 : leaving === 'left' ? -600 : drag;

  return (
    <div className="page deck-page">
      <div className="deck-top">
        <Link to={`/employer/jobs/${job.id}`} className="btn icon-only" aria-label={t('back')}><ChevronLeft size={20} className="flip-rtl" /></Link>
        <div className="row-main">
          <span className="studio-kicker">{tr('deck_progress').replace('{total}', String(total)).replace('{reviewed}', String(reviewed))}</span>
          <Link to={`/employer/jobs/${job.id}`} className="deck-job">{job.title}</Link>
        </div>
        <button className={'btn icon-only' + (showFilters ? ' primary' : '')} onClick={() => setShowFilters((s) => !s)} aria-label={t('filters')}><SlidersHorizontal size={18} /></button>
        <Link className="btn icon-only" to={`/employer/jobs/${job.id}/shortlist`} aria-label={t('shortlist')}><Star size={18} /></Link>
      </div>

      {showFilters && (
        <div className="card filters">
          {catalog.languages.slice(0, 4).map((l) => (
            <label key={l.code}>{l.name} at least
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
          <label>Within (km)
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
          <button type="button" className="btn soft small-btn" onClick={() => setMoreF(true)}>
            <SlidersHorizontal size={14} /> {t('more_filters')}{activeCount(filters.extra || {}) ? ` · ${activeCount(filters.extra || {})}` : ''}
          </button>
          <Sheet open={moreF} title={t('more_filters')} count={total} onClose={() => setMoreF(false)} onReset={() => setFilters({ ...filters, extra: {} })}>
            <CandidateFilterFields f={filters.extra || {}} set={(k, v) => setFilters((x) => x && ({ ...x, extra: { ...(x.extra || {}), [k]: v } }))} catalog={catalog} />
          </Sheet>
          {'gender' in filters && (
            <label>Gender (casting)
              <select value={filters.gender || ''} onChange={(e) => setFilters({ ...filters, gender: e.target.value || null })}>
                <option value="">{tr('any')}</option><option value="female">{tr('female')}</option><option value="male">{tr('male')}</option>
              </select>
            </label>
          )}
        </div>
      )}

      <div className="deck">
        {!current && <div className="card center muted">{t('no_more')}</div>}
        {cards.slice(0, 2).reverse().map((c) => {
          const top = c.id === current?.id;
          return (
            <div
              key={c.id}
              className={'swipe-card' + (top ? ' top' : ' under')}
              style={top ? { transform: `translateX(${offset}px) rotate(${offset / 25}deg)`, transition: startX.current === null ? 'transform .22s' : 'none' } : undefined}
              onPointerDown={top ? onDown : undefined}
              onPointerMove={top ? onMove : undefined}
              onPointerUp={top ? onUp : undefined}
              onPointerCancel={top ? onUp : undefined}
            >
              {top && drag > 40 && <div className="stamp yes">{tr('stamp_yes')}</div>}
              {top && drag < -40 && <div className="stamp no">{tr('stamp_no')}</div>}
              <VideoPlayer src={c.vesume?.play_url || null} poster={c.vesume?.thumb_url} vtt={c.vesume?.captions_vtt} stamp={c.vesume?.created} autoPlay={top} muted loop controls={more} className="deck-video" />
              <div className="card-info">
                <div className="card-kicker">{c.applied ? tr('from_applied').replace(/^[\s·,-]+/, '') : tr('from_search').replace(/^[\s·,-]+/, '')}</div>
                <div className="row between">
                  <strong className="card-name">{c.name}</strong>
                  {c.match && <span className="match" title={tr('pct_match').replace('{n}', String(c.match.score))}>{c.match.score}</span>}
                </div>
                {c.area && <div className="small">{c.area}</div>}
                <div className="tags">
                  {c.languages.map((l) => <Tag key={l.code} tone="good">{l.name} {label(l.level)}{l.heard ? ` (${tr('heard')}: ${label(l.heard)})` : ''}</Tag>)}
                </div>
                {c.vesume && <HintBox video={c.vesume} compact />}
                {more && (
                  <div className="more">
                    {c.skills.length > 0 && <div className="tags">{c.skills.map((s) => <Tag key={s}>{s}</Tag>)}</div>}
                    <div className="small">
                      {label(c.availability)} · {label(c.experience)}
                      {c.pay && (c.pay.min || c.pay.max) ? ` · ${c.pay.min || ''}–${c.pay.max || ''} ${c.pay.currency} ${label(c.pay.period)}` : ''}
                    </div>
                    <CandidateFacts c={c} />
                    {c.match && c.match.reasons.length > 0 && <div className="small muted">{tr('why')}: {c.match.reasons.join(' · ')}</div>}
                    {c.casting && <div className="small muted">{tr('casting_details')}: {Object.entries(c.casting).filter(([, v]) => v).map(([k, v]) => `${k.replace('_', ' ')} ${v}`).join(' · ')}</div>}
                    {c.vesume?.transcript && <p className="small transcript">{c.vesume.transcript}</p>}
                    {c.vesume && <ReportButton videoId={c.vesume.id} />}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
      <div className="deck-actions" dir="ltr">
        <button className="round no" onClick={() => swipe('left')} disabled={!current} aria-label={t('reject')}><X size={28} /></button>
        <button className="round undo" onClick={undo} aria-label={t('undo')}><RotateCcw size={20} /></button>
        <button className="round yes" onClick={() => swipe('right')} disabled={!current} aria-label={t('shortlist_btn')}><Check size={30} /></button>
      </div>
      <div className="swipe-hint" dir="ltr"><span>{t('swipe_pass')}</span><span>{t('swipe_yes')}</span></div>
      <p className="muted small center">{tr('deck_help')} {t('hint_note')}</p>
      <ErrorNote error={error} />
    </div>
  );
}
