import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, type Application } from '../../api';
import { label, useI18n, tr } from '../../i18n';
import { PageSkeleton } from '../../components/ui';

const fmt = (s: string) => new Date(s.replace(' ', 'T') + 'Z').toLocaleString(document.documentElement.lang === 'ar' ? 'ar-EG' : [], { dateStyle: 'medium', timeStyle: 'short' });

// Screens C6 (status per job) and C8 (pick a round 2 slot).
export default function Applications() {
  const { t } = useI18n();
  const [apps, setApps] = useState<Application[] | null>(null);
  const [error, setError] = useState('');
  const load = () => api<{ applications: Application[] }>('/candidate/applications').then((o) => setApps(o.applications));
  useEffect(() => {
    load();
  }, []);
  const book = async (appId: number, slotId: number) => {
    try {
      await api(`/candidate/applications/${appId}/book`, { slot_id: slotId });
      load();
    } catch (e: any) {
      setError(e.message);
    }
  };
  if (!apps) return <PageSkeleton />;
  return (
    <div className="page narrow-page">
      <h2>{t('my_applications')}</h2>
      {apps.length === 0 && <p className="muted">{t('no_applications')}</p>}
      {error && <p className="error">{error}</p>}
      {apps.map((a) => (
        <div className="card" key={a.id}>
          <div className="row between">
            <div>
              <strong>{a.job.title}</strong>
              <div className="muted small">{a.job.employer}{a.job.area ? ` · ${a.job.area}` : ''}</div>
            </div>
            <span className={`status s-${a.status}`}>{t(`status_${a.status}` as any)}</span>
          </div>
          {a.status === 'answer_questions' && (
            <div className="action">
              {a.questions_deadline && <div className="muted small">{t('deadline')}: {fmt(a.questions_deadline)}</div>}
              <Link className="btn primary" to={`/me/applications/${a.id}/answer`}>
                🎥 {t('answer_questions')} ({a.questions.filter((q) => q.answer).length}/{a.questions.length})
              </Link>
            </div>
          )}
          {a.status === 'round2' && (
            <div className="action">
              {a.booked_slot ? (
                <p className="success">✓ {t('booked')}: {fmt(a.booked_slot.start)} · {label(a.booked_slot.mode)} {a.booked_slot.location || ''}</p>
              ) : (
                <>
                  <div className="small"><b>{t('pick_slot')}</b></div>
                  {a.slots.length === 0 && <p className="muted small">{tr('times_soon')}</p>}
                </>
              )}
              <div className="slots">
                {a.slots.filter((s) => !a.booked_slot || s.id !== a.booked_slot.id).map((s) => (
                  <button key={s.id} className="btn ghost" onClick={() => book(a.id, s.id)}>
                    {fmt(s.start)} · {label(s.mode)}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
