import { useState } from 'react';
import { Star } from 'lucide-react';
import { api, ApiError, type Application } from '../api';
import { useI18n } from '../i18n';
import { useToast } from './ui';

/** The candidate rates the employer after the interview (shown publicly as an average once there are a few). */
export default function RateEmployer({ app, onDone }: { app: Application; onDone: () => void }) {
  const { t } = useI18n();
  const toast = useToast();
  const [stars, setStars] = useState(app.my_review?.stars || 0);
  const [comment, setComment] = useState(app.my_review?.comment || '');
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(!app.my_review);
  const send = async () => {
    setBusy(true);
    try {
      await api(`/candidate/applications/${app.id}/review`, { stars, comment });
      toast(t('thanks_review'), 'good');
      setEditing(false);
      onDone();
    } catch (e) { toast((e as ApiError).message, 'bad'); }
    setBusy(false);
  };
  return (
    <div className="card rate-card">
      <strong>{t('rate_employer').replace('{employer}', app.job.employer || '')}</strong>
      <span className="muted small">{t('rate_employer_note')}</span>
      <div className="stars big-stars" role="radiogroup" aria-label={t('rate_employer').replace('{employer}', '')}>
        {[1, 2, 3, 4, 5].map((n) => (
          <button key={n} className={n <= stars ? 'on' : ''} disabled={!editing} aria-label={String(n)} onClick={() => setStars(n)}>
            <Star size={30} fill={n <= stars ? 'currentColor' : 'none'} />
          </button>
        ))}
      </div>
      {editing ? (
        <>
          <textarea rows={2} placeholder={t('review_ph')} value={comment} onChange={(e) => setComment(e.target.value)} />
          <button className="btn primary" disabled={!stars || busy} onClick={send}>{t('send_review')}</button>
        </>
      ) : (
        <button className="link" onClick={() => setEditing(true)}>{t('edit_review')}</button>
      )}
    </div>
  );
}
