import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CalendarDays, CalendarPlus, MapPin, MessageCircle, Phone, Video } from 'lucide-react';
import { api, serverUrl, type Slot } from '../../api';
import { useI18n } from '../../i18n';
import { Avatar, EmptyState, localTime, PageSkeleton } from '../../components/ui';

interface CalSlot extends Slot {
  job: { id: number; title: string };
  applicant?: { id: number; name: string; photo: string | null; phone: string };
}

const dayKey = (iso: string) => {
  const d = new Date(iso.replace(' ', 'T') + 'Z');
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
};

export default function Calendar() {
  const { t, lang } = useI18n();
  const [slots, setSlots] = useState<CalSlot[] | null>(null);
  const [showFree, setShowFree] = useState(false);
  useEffect(() => {
    api<{ slots: CalSlot[] }>('/employer/calendar').then((x) => setSlots(x.slots));
  }, []);
  if (!slots) return <PageSkeleton />;
  const now = Date.now();
  const upcoming = slots.filter((s) => new Date(s.start.replace(' ', 'T') + 'Z').getTime() > now - 3600e3);
  const shown = upcoming.filter((s) => showFree || s.applicant);
  const booked = upcoming.filter((s) => s.applicant).length;
  const todayKey = dayKey(new Date().toISOString().slice(0, 19).replace('T', ' '));
  const days: { key: string; label: string; items: CalSlot[] }[] = [];
  for (const s of shown) {
    const key = dayKey(s.start);
    if (!days.length || days[days.length - 1].key !== key)
      days.push({ key, label: key === todayKey ? t('today') : localTime(s.start, lang, { weekday: 'long', day: 'numeric', month: 'long' }), items: [] });
    days[days.length - 1].items.push(s);
  }
  return (
    <div className="page narrow-page">
      <div className="page-head">
        <h1 className="page-title">{t('tab_calendar')}</h1>
        <div className="segmented">
          <button className={!showFree ? 'on' : ''} onClick={() => setShowFree(false)}>{t('booked')} · {booked}</button>
          <button className={showFree ? 'on' : ''} onClick={() => setShowFree(true)}>{t('all_slots')}</button>
        </div>
      </div>
      {days.length === 0 && (
        <EmptyState icon={<CalendarDays size={34} />} title={t('cal_empty')} text={t('cal_empty_text')}
          action={<Link className="btn primary" to="/employer/jobs">{t('my_jobs')}</Link>} />
      )}
      {days.map((d) => (
        <section key={d.key}>
          <h4 className="section-label">{d.label}</h4>
          <div className="list-card">
            {d.items.map((s) => (
              <div key={s.id} className={'cal-row' + (s.applicant ? '' : ' free')}>
                <div className="cal-time">
                  <strong>{localTime(s.start, lang, { hour: '2-digit', minute: '2-digit' })}</strong>
                  <span className="muted small">{s.duration_minutes} {t('min')}</span>
                </div>
                <div className="cal-main">
                  {s.applicant ? (
                    <div className="row" style={{ flexWrap: 'nowrap', margin: 0 }}>
                      <Avatar name={s.applicant.name} src={serverUrl(s.applicant.photo)} size={36} />
                      <div className="col" style={{ gap: 0, minWidth: 0 }}>
                        <strong>{s.applicant.name}</strong>
                        <Link className="muted small" to={`/employer/jobs/${s.job.id}/shortlist`}>{s.job.title}</Link>
                      </div>
                    </div>
                  ) : (
                    <div className="col" style={{ gap: 0 }}>
                      <span className="muted">{t('slot_free')}</span>
                      <Link className="muted small" to={`/employer/jobs/${s.job.id}`}>{s.job.title}</Link>
                    </div>
                  )}
                  <div className="cal-where small muted">
                    {s.mode === 'video' ? <Video size={14} /> : <MapPin size={14} />} {s.interview_id ? t('iv_in_app') : s.location || t(s.mode === 'video' ? 'lbl_video' : 'lbl_in_person')}
                  </div>
                  {s.applicant && (
                    <div className="cal-actions">
                      {s.interview_id && <Link className="btn small-btn iv-btn" to={`/employer/interviews/${s.interview_id}`}><Video size={15} /> {t('iv_open_room')}</Link>}
                      <Link className="btn small-btn soft" to={`/messages/${s.applicant.id}`}><MessageCircle size={15} /> {t('message')}</Link>
                      {s.applicant.phone && <a className="btn small-btn" href={`tel:${s.applicant.phone}`}><Phone size={15} /> {t('call')}</a>}
                      <a className="btn small-btn" href={serverUrl(`/api/jabjob/slots/${s.id}/ics`)}><CalendarPlus size={15} /> {t('add_to_calendar')}</a>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
