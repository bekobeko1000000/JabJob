import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Award, BadgeCheck, Banknote, Check, Clock, Heart, MapPin } from 'lucide-react';
import { api, serverUrl, type Job } from '../api';
import { useAuth } from '../auth';
import { label, useI18n } from '../i18n';
import { haptic } from '../theme';
import { Avatar, useToast } from './ui';

export const payText = (j: Job) =>
  j.pay && (j.pay.min || j.pay.max)
    ? `${[j.pay.min, j.pay.max].filter(Boolean).map((n) => n.toLocaleString()).join('–')} ${j.pay.currency} ${label(j.pay.period)}`
    : '';

/** A job in a list: logo, title, employer, facts, match and a heart to save it. */
export default function JobItem({ job, compact, onSaved }: { job: Job; compact?: boolean; onSaved?: (saved: boolean) => void }) {
  const { me } = useAuth();
  const { t } = useI18n();
  const toast = useToast();
  const [saved, setSaved] = useState(!!job.saved);
  const toggle = async (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    const next = !saved;
    setSaved(next);
    haptic(10);
    try {
      await api('/candidate/saved', { job_token: job.share_token, saved: next });
      toast(t(next ? 'job_saved' : 'job_unsaved'), 'info');
      onSaved?.(next);
    } catch {
      setSaved(!next);
    }
  };
  const score = job.match_score ?? null;
  return (
    <Link to={`/j/${job.share_token}`} className={'card job-item job-card' + (compact ? ' compact' : '')}>
      <div className="job-item-head">
        <Avatar name={job.employer} src={serverUrl(job.employer_photo || null)} size={compact ? 40 : 46} />
        <div className="job-item-title">
          <strong>{job.headcount > 1 ? `${job.headcount} × ` : ''}{job.title}</strong>
          <span className="muted small">
            {job.employer} {job.employer_verified && <BadgeCheck size={14} className="verified" />}
            {job.employer_top && <span className="top-pill"><Award size={11} /> {t('top_employer')}</span>}
          </span>
        </div>
        {me?.role === 'candidate' && (
          <button className={'heart' + (saved ? ' on' : '')} onClick={toggle} aria-label={t('save_job')} aria-pressed={saved}>
            <Heart size={20} />
          </button>
        )}
      </div>
      <div className="job-facts">
        {job.area && <span><MapPin size={14} /> {job.area.name}</span>}
        {job.availability && <span><Clock size={14} /> {label(job.availability)}</span>}
        {payText(job) && <span><Banknote size={14} /> {payText(job)}</span>}
      </div>
      {(job.applied || score !== null) && (
        <div className="job-item-foot">
          {job.applied ? (
            <span className="tag good"><Check size={13} /> {t('applied_tag')}</span>
          ) : score !== null ? (
            <span className={'match-pill' + (score >= 70 ? ' high' : score >= 45 ? ' mid' : '')}>{score}% {t('match_word')}</span>
          ) : null}
        </div>
      )}
    </Link>
  );
}
