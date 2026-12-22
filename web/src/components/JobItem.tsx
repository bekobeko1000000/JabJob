import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Award, BadgeCheck, Building, Check, Clock, Flame, Heart, MapPin, Sparkle } from 'lucide-react';
import { api, serverUrl, type Job } from '../api';
import { useAuth } from '../auth';
import { label, useI18n } from '../i18n';
import { haptic } from '../theme';
import { ago, Avatar, useToast } from './ui';

/** "8,000–12,000 EGP per month". The numbers are kept left to right so a range never reads backwards in Arabic. */
export const payText = (j: Job, evenHidden = false) =>
  (evenHidden || !j.hide_pay) && j.pay && (j.pay.min || j.pay.max)
    ? `\u2066${[j.pay.min, j.pay.max].filter(Boolean).map((n) => n.toLocaleString('en')).join('–')}\u2069 ${label('cur_' + j.pay.currency)} ${label(j.pay.period)}`
    : '';

/** A job in a list: logo, title, employer, facts, match and a heart to save it. */
export default function JobItem({ job, compact, onSaved }: { job: Job; compact?: boolean; onSaved?: (saved: boolean) => void }) {
  const { me } = useAuth();
  const { t, lang } = useI18n();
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
        <Avatar name={job.employer || '?'} src={serverUrl(job.employer_photo || null)} size={compact ? 40 : 46} />
        <div className="job-item-title">
          <strong>{job.headcount > 1 ? `${job.headcount} × ` : ''}{job.title}</strong>
          <span className="muted small">
            {job.employer || t('confidential_company')} {job.employer_verified && <BadgeCheck size={14} className="verified" />}
            {job.employer_top && <span className="top-pill"><Award size={11} /> {t('top_employer')}</span>}
          </span>
        </div>
        {me?.role === 'candidate' && (
          <button className={'heart' + (saved ? ' on' : '')} onClick={toggle} aria-label={t('save_job')} aria-pressed={saved}>
            <Heart size={20} />
          </button>
        )}
      </div>
      {payText(job) && <div className="job-pay">{payText(job)}</div>}
      <div className="job-facts">
        {job.area && <span><MapPin size={14} /> {job.area.name}</span>}
        {job.availability && <span><Clock size={14} /> {label(job.availability)}</span>}
        {job.workplace && job.workplace !== 'onsite' && <span><Building size={14} /> {label('wp_' + job.workplace)}</span>}
      </div>
      <div className="job-item-foot">
        {job.applied ? (
          <span className="tag good"><Check size={13} /> {t('applied_tag')}</span>
        ) : score !== null ? (
          <span className={'match-pill' + (score >= 70 ? ' high' : score >= 45 ? ' mid' : '')}>{score}% {t('match_word')}</span>
        ) : null}
        {job.label === 'first' && <span className="tag info"><Sparkle size={12} /> {t('be_the_first')}</span>}
        {job.label === 'few' && <span className="tag warn"><Flame size={12} /> {t('few_applicants')}</span>}
        {job.posted && <span className="muted small push-end">{ago(job.posted, lang)}</span>}
      </div>
    </Link>
  );
}
