import { useEffect, useMemo, useState } from 'react';
import { BellPlus, BellRing, Trash2 } from 'lucide-react';
import { api, type JobAlert } from '../../api';
import { useAuth } from '../../auth';
import { label, useI18n } from '../../i18n';
import { EmptyState, PageSkeleton, useToast } from '../../components/ui';
import SearchPicker, { titleOptions } from '../../components/SearchPicker';

/** Job alerts: saved searches that send new jobs by WhatsApp and push, about once a day. */
export default function Alerts() {
  const { catalog } = useAuth();
  const { t } = useI18n();
  const toast = useToast();
  const [alerts, setAlerts] = useState<JobAlert[] | null>(null);
  const [roleId, setRoleId] = useState('');
  const [city, setCity] = useState('');
  const [q, setQ] = useState('');
  const cities = useMemo(() => [...new Set((catalog?.areas || []).map((a) => a.city))].sort(), [catalog]);
  useEffect(() => {
    api<{ alerts: JobAlert[] }>('/candidate/alerts').then((o) => setAlerts(o.alerts));
  }, []);
  const add = async () => {
    try {
      const out = await api<{ alerts: JobAlert[] }>('/candidate/alerts', { q, role_id: roleId || null, city: city || null });
      setAlerts(out.alerts);
      setQ('');
      toast(t('alert_created'));
    } catch (e: any) {
      toast(e.message, 'bad');
    }
  };
  const del = async (id: number) => {
    const out = await api<{ alerts: JobAlert[] }>(`/candidate/alerts/${id}/delete`, {});
    setAlerts(out.alerts);
  };
  if (!alerts || !catalog) return <PageSkeleton />;
  return (
    <div className="page narrow-page">
      <h1 className="page-title">{t('job_alerts')}</h1>
      <p className="muted">{t('alerts_intro')}</p>
      <div className="card">
        <div className="filters">
          <SearchPicker name="role" title={t('pick_role')} placeholder={t('all_roles')} options={titleOptions(catalog)} categories={catalog.categories}
            value={roleId ? [+roleId] : []} onChange={(v) => setRoleId(v[0] ? String(v[0]) : '')} />
          <select value={city} onChange={(e) => setCity(e.target.value)}>
            <option value="">{t('all_cities')}</option>
            {cities.map((c) => <option key={c} value={c}>{catalog.areas.find((a) => a.city === c)?.city_name || c}</option>)}
          </select>
        </div>
        <input placeholder={t('alert_words')} value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="btn primary block" onClick={add}><BellPlus size={17} /> {t('create_alert')}</button>
      </div>
      {alerts.length === 0 ? (
        <EmptyState icon={<BellRing size={34} />} title={t('alerts_empty')} />
      ) : (
        <div className="list-card">
          {alerts.map((a) => (
            <div key={a.id} className="list-row">
              <span className="row-icon good"><BellRing size={19} /></span>
              <span className="row-main">
                <span className="row-title">{a.name}</span>
                <span className="row-sub">{[a.role, a.city, a.availability && label(a.availability)].filter(Boolean).join(' · ') || t('all_jobs')}</span>
              </span>
              <button className="icon-btn" onClick={() => del(a.id)} aria-label={t('delete')}><Trash2 size={18} /></button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
