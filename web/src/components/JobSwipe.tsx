import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { BadgeCheck, Check, Heart, Info, Star, Undo2, X } from 'lucide-react';
import { api, ApiError, serverUrl, type Job } from '../api';
import { useAuth } from '../auth';
import { label, useI18n } from '../i18n';
import { haptic } from '../theme';
import { useToast } from './ui';
import { payText } from './JobItem';
import StoryBars from './StoryBars';
import VideoPlayer from './VideoPlayer';

type Dir = 'left' | 'right' | 'super';
interface Story { kind: 'video' | 'photo' | 'plain'; src?: string; poster?: string | null }

/** The job's stories: its own video, then the workplace photos. */
function stories(j: Job): Story[] {
  const out: Story[] = [];
  if (j.job_video?.play_url) out.push({ kind: 'video', src: j.job_video.play_url, poster: j.job_video.thumb_url });
  (j.covers || []).forEach((u) => out.push({ kind: 'photo', src: u }));
  if (!out.length) out.push(j.employer_photo ? { kind: 'photo', src: j.employer_photo } : { kind: 'plain' });
  return out;
}

/** Candidate jobs as a full-screen swipe deck. Right applies right here with the main Vesume
 *  (with Undo), left skips, the star is the day's Super apply, tap the sides for photos. */
export default function JobSwipe({ jobs }: { jobs: Job[] }) {
  const { t } = useI18n();
  const { me } = useAuth();
  const nav = useNavigate();
  const toast = useToast();
  const signedIn = me?.role === 'candidate';
  const [deck] = useState(() => jobs.filter((j) => !j.applied));
  const [i, setI] = useState(0);
  const [story, setStory] = useState(0);
  const [drag, setDrag] = useState({ x: 0, y: 0 });
  const [leaving, setLeaving] = useState<Dir | null>(null);
  const [last, setLast] = useState<{ appId: number; index: number; title: string; super: boolean } | null>(null);
  const [superLeft, setSuperLeft] = useState<number | null>(null);
  const start = useRef<{ x: number; y: number } | null>(null);
  const cardRef = useRef<HTMLDivElement>(null);
  const current = deck[i];
  const list = current ? stories(current) : [];

  useEffect(() => {
    if (signedIn) api<{ left: number }>('/candidate/super').then((o) => setSuperLeft(o.left)).catch(() => {});
  }, [signedIn]);
  useEffect(() => {
    if (!last) return;
    const timer = setTimeout(() => setLast(null), 8000);
    return () => clearTimeout(timer);
  }, [last]);

  const next = () => { setLeaving(null); setDrag({ x: 0, y: 0 }); setStory(0); setI((n) => n + 1); };

  const swipe = useCallback(async (dir: Dir) => {
    if (!current || leaving) return;
    if (dir !== 'left' && !signedIn) return nav(`/j/${current.share_token}`);
    if (dir === 'super' && superLeft === 0) { toast(t('super_used'), 'info'); return; }
    haptic(dir === 'super' ? 24 : 12);
    setLeaving(dir);
    if (dir === 'left') { setTimeout(next, 240); return; }
    try {
      const out = await api<{ application: { id: number }; super_left: number }>('/candidate/apply', {
        share_token: current.share_token, super: dir === 'super' || undefined,
      });
      setSuperLeft(out.super_left);
      setLast({ appId: out.application.id, index: i, title: current.title, super: dir === 'super' });
      setTimeout(next, 240);
    } catch (e) {
      setLeaving(null);
      setDrag({ x: 0, y: 0 });
      if (e instanceof ApiError && e.code === 'vesume_required') {
        toast(t('apply_needs_vesume'), 'info');
        nav(`/j/${current.share_token}/interview`);
      } else toast(e instanceof ApiError ? e.message : t('could_not_apply'), 'bad');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [current, leaving, signedIn, superLeft, i]);

  const undo = async () => {
    if (!last) return;
    try {
      await api(`/candidate/applications/${last.appId}/undo`, {});
      if (last.super) setSuperLeft((n) => (n ?? 0) + 1);
      setI(last.index);
      setStory(0);
      setLast(null);
      toast(t('apply_undone'), 'info');
    } catch (e) { toast((e as ApiError).message, 'bad'); }
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).tagName === 'INPUT') return;
      if (e.key === 'ArrowRight') swipe('right');
      if (e.key === 'ArrowLeft') swipe('left');
      if (e.key === 'ArrowUp') swipe('super');
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [swipe]);

  const save = async () => {
    if (!current) return;
    if (!signedIn) return nav(`/j/${current.share_token}`);
    try {
      await api('/candidate/saved', { job_token: current.share_token, saved: true });
      toast(t('job_saved'), 'info');
    } catch (e: any) {
      toast(e.message, 'bad');
    }
  };

  const onUp = (e: React.PointerEvent) => {
    if (!start.current) return;
    start.current = null;
    if (drag.x > 110) return swipe('right');
    if (drag.x < -110) return swipe('left');
    if (drag.y < -130 && Math.abs(drag.x) < 80) return swipe('super');
    if (Math.abs(drag.x) < 6 && Math.abs(drag.y) < 6 && current) {
      const box = cardRef.current?.getBoundingClientRect();
      if (box) {
        const f = (e.clientX - box.left) / box.width;
        const rtl = document.documentElement.dir === 'rtl';
        const fwd = rtl ? f < 0.3 : f > 0.7;
        const back = rtl ? f > 0.7 : f < 0.3;
        if (fwd) setStory((s) => Math.min(s + 1, list.length - 1));
        else if (back) setStory((s) => Math.max(0, s - 1));
        else if (e.clientY - box.top > box.height * 0.55) nav(`/j/${current.share_token}`);
      }
    }
    setDrag({ x: 0, y: 0 });
  };
  const off = leaving === 'right' ? { x: 700, y: 0 } : leaving === 'left' ? { x: -700, y: 0 } : leaving === 'super' ? { x: 0, y: -900 } : drag;

  return (
    <div className="job-swipe full">
      <div className="deck">
        {!current && (
          <div className="deck-empty">
            <strong>{t('no_more')}</strong>
            <Link className="btn soft" to="/me/applications">{t('tab_applications')}</Link>
          </div>
        )}
        {deck.slice(i, i + 2).reverse().map((j) => {
          const top = j.id === current?.id;
          const all = stories(j);
          const s = all[top ? Math.min(story, all.length - 1) : 0];
          return (
            <div key={j.id} ref={top ? cardRef : undefined} className={'swipe-card job-swipe-card' + (top ? ' top' : ' under')}
              style={top ? { transform: `translate(${off.x}px, ${Math.min(0, off.y)}px) rotate(${off.x / 25}deg)`, transition: start.current === null ? 'transform .24s' : 'none' } : undefined}
              onPointerDown={top ? (e) => { if (!(e.target as HTMLElement).closest('button, a')) start.current = { x: e.clientX, y: e.clientY }; } : undefined}
              onPointerMove={top ? (e) => start.current && setDrag({ x: e.clientX - start.current.x, y: e.clientY - start.current.y }) : undefined}
              onPointerUp={top ? onUp : undefined} onPointerCancel={top ? onUp : undefined}>
              {s.kind === 'video' && <VideoPlayer key={j.id + 'v'} src={s.src || null} poster={s.poster} autoPlay={top} muted loop controls={false} className="deck-video" />}
              {s.kind === 'photo' && <img className="job-swipe-bg photo" src={serverUrl(s.src || '') || ''} alt="" draggable={false} />}
              {top && all.length > 1 && <StoryBars count={all.length} index={Math.min(story, all.length - 1)} />}
              {top && drag.x > 40 && <div className="stamp yes">{t('apply')}</div>}
              {top && drag.x < -40 && <div className="stamp no">{t('stamp_skip')}</div>}
              {top && drag.y < -60 && Math.abs(drag.x) < 60 && <div className="stamp star">{t('super_apply')}</div>}
              {j.match_score != null && <span className="job-swipe-score">{j.match_score}</span>}
              <div className="card-info">
                <div className="card-kicker">{j.employer || t('confidential_company')} {j.employer_verified && <BadgeCheck size={14} />}</div>
                <strong className="card-name">{j.headcount > 1 ? `${j.headcount} × ` : ''}{j.title}</strong>
                <div className="small">{[j.area?.name, payText(j), label(j.availability)].filter(Boolean).join(' · ')}</div>
                <div className="tags">
                  {(j.languages || []).map((l) => <span key={l.code} className="tag">{l.name} {label(l.min_level)}</span>)}
                </div>
              </div>
            </div>
          );
        })}
        {current && (
          <div className="deck-actions float" dir="ltr">
            <button className="round small" onClick={save} aria-label={t('save_job')} title={t('save_job')}><Heart size={20} /></button>
            <button className="round no" onClick={() => swipe('left')} aria-label={t('stamp_skip')} title={t('stamp_skip')}><X size={30} /></button>
            <button className={'round star' + (superLeft === 0 ? ' spent' : '')} onClick={() => swipe('super')}
              aria-label={t('super_apply')} title={t('super_apply_help')}><Star size={22} fill="currentColor" /></button>
            <button className="round yes" onClick={() => swipe('right')} aria-label={t('apply')} title={t('apply_with_vesume')}><Check size={32} /></button>
            <Link className="round small" to={`/j/${current.share_token}`} aria-label={t('job_details')} title={t('job_details')}><Info size={20} /></Link>
          </div>
        )}
      </div>
      {last && (
        <div className="undo-bar" role="status">
          <span>{last.super ? t('super_applied_to') : t('applied_to')} <b>{last.title}</b></span>
          <button className="btn small-btn lime" onClick={undo}><Undo2 size={15} /> {t('undo')}</button>
        </div>
      )}
      {signedIn && superLeft !== null && <p className="muted small center super-left">{t(superLeft ? 'super_left_1' : 'super_left_0')}</p>}
    </div>
  );
}
