import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Check, Heart, X } from 'lucide-react';
import { api, serverUrl, type Job } from '../api';
import { label, useI18n } from '../i18n';
import { haptic } from '../theme';
import { useToast } from './ui';
import { payText } from './JobItem';

/** Candidate jobs as a swipe deck: right opens the job to apply with a Vesume, left skips. */
export default function JobSwipe({ jobs }: { jobs: Job[] }) {
  const { t } = useI18n();
  const nav = useNavigate();
  const toast = useToast();
  const [i, setI] = useState(0);
  const [drag, setDrag] = useState(0);
  const [leaving, setLeaving] = useState<'left' | 'right' | null>(null);
  const startX = useRef<number | null>(null);
  const deck = jobs.filter((j) => !j.applied);
  const current = deck[i];

  const swipe = useCallback((dir: 'left' | 'right') => {
    if (!current || leaving) return;
    haptic(12);
    setLeaving(dir);
    setTimeout(() => {
      setLeaving(null);
      setDrag(0);
      if (dir === 'right') nav(`/j/${current.share_token}`);
      else setI((n) => n + 1);
    }, 220);
  }, [current, leaving, nav]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).tagName === 'INPUT') return;
      if (e.key === 'ArrowRight') swipe('right');
      if (e.key === 'ArrowLeft') swipe('left');
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [swipe]);

  const save = async () => {
    if (!current) return;
    try {
      await api('/candidate/saved', { job_token: current.share_token, saved: true });
      toast(t('job_saved'), 'info');
    } catch (e: any) {
      toast(e.message, 'bad');
    }
  };

  const onUp = () => {
    if (startX.current === null) return;
    startX.current = null;
    if (drag > 110) swipe('right');
    else if (drag < -110) swipe('left');
    else setDrag(0);
  };
  const offset = leaving === 'right' ? 600 : leaving === 'left' ? -600 : drag;

  return (
    <div className="job-swipe">
      <div className="deck">
        {!current && <div className="card center muted">{t('no_more')}</div>}
        {deck.slice(i, i + 2).reverse().map((j) => {
          const top = j.id === current?.id;
          return (
            <div key={j.id} className={'swipe-card job-swipe-card' + (top ? ' top' : ' under')}
              style={top ? { transform: `translateX(${offset}px) rotate(${offset / 25}deg)`, transition: startX.current === null ? 'transform .22s' : 'none' } : undefined}
              onPointerDown={top ? (e) => { startX.current = e.clientX; } : undefined}
              onPointerMove={top ? (e) => startX.current !== null && setDrag(e.clientX - startX.current) : undefined}
              onPointerUp={top ? onUp : undefined} onPointerCancel={top ? onUp : undefined}>
              {j.employer_photo && <img className="job-swipe-bg" src={serverUrl(j.employer_photo) || ''} alt="" />}
              {top && drag > 40 && <div className="stamp yes">{t('apply')}</div>}
              {top && drag < -40 && <div className="stamp no">{t('stamp_skip')}</div>}
              {j.match_score != null && <span className="job-swipe-score">{j.match_score}</span>}
              <div className="card-info">
                <div className="card-kicker">{j.employer}</div>
                <strong className="card-name">{j.headcount > 1 ? `${j.headcount} × ` : ''}{j.title}</strong>
                <div className="small">{[j.area?.name, payText(j), label(j.availability)].filter(Boolean).join(' · ')}</div>
                <div className="tags">
                  {(j.languages || []).map((l) => <span key={l.code} className="tag">{l.name} {label(l.min_level)}</span>)}
                </div>
              </div>
            </div>
          );
        })}
      </div>
      <div className="deck-actions" dir="ltr">
        <button className="round no" onClick={() => swipe('left')} disabled={!current} aria-label={t('stamp_skip')}><X size={28} /></button>
        <button className="round small" onClick={save} disabled={!current} aria-label={t('save_job')}><Heart size={20} /></button>
        <button className="round yes" onClick={() => swipe('right')} disabled={!current} aria-label={t('apply')}><Check size={30} /></button>
      </div>
      <div className="swipe-hint" dir="ltr"><span>{t('swipe_skip')}</span><span>{t('apply_with_vesume')}</span></div>
    </div>
  );
}
