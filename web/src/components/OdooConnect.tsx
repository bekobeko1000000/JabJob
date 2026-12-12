import { useEffect, useState } from 'react';
import { Link2, Unplug } from 'lucide-react';
import { api, ApiError, type OdooLink } from '../api';
import { useI18n } from '../i18n';
import { useToast } from './ui';

// Link the company's own Odoo: hired people are added there as employees.
export default function OdooConnect() {
  const { t } = useI18n();
  const toast = useToast();
  const [o, setO] = useState<OdooLink | null>(null);
  const [key, setKey] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => { api<{ odoo: OdooLink }>('/employer/odoo').then((x) => setO(x.odoo)).catch(() => {}); }, []);
  if (!o) return null;

  const call = async (path: string, payload: Record<string, unknown>) => {
    setBusy(true);
    try {
      const out = await api<{ odoo: OdooLink; ok?: boolean }>(path, payload);
      setO(out.odoo);
      setKey('');
      if (out.ok === true) toast(t('odoo_ok'), 'good');
      else if (out.ok === false) toast(t('odoo_fail') + (out.odoo.status ? `: ${out.odoo.status}` : ''), 'bad');
      else toast(t('saved'), 'good');
    } catch (e) { toast((e as ApiError).message, 'bad'); }
    setBusy(false);
  };
  const save = () => call('/employer/odoo', { url: o.url, db: o.db, login: o.login, key: key || undefined, auto: o.auto });

  return (
    <div className="card form-card odoo-card">
      <h3><Link2 size={18} /> {t('odoo_title')} {o.connected && <span className="tag good">{t('odoo_connected')}</span>}</h3>
      <p className="muted small">{t('odoo_help')}</p>
      <label>{t('odoo_url')}<input dir="ltr" type="url" placeholder="https://yourcompany.odoo.com" value={o.url} onChange={(e) => setO({ ...o, url: e.target.value })} /></label>
      <div className="two-col">
        <label>{t('odoo_db')}<input dir="ltr" value={o.db} onChange={(e) => setO({ ...o, db: e.target.value })} /></label>
        <label>{t('odoo_login')}<input dir="ltr" value={o.login} onChange={(e) => setO({ ...o, login: e.target.value })} /></label>
      </div>
      <label>{t('odoo_key')} <span className="muted small">{o.has_key ? t('odoo_key_saved') : t('odoo_key_help')}</span>
        <input dir="ltr" type="password" autoComplete="off" value={key} onChange={(e) => setKey(e.target.value)} />
      </label>
      <label className="check">
        <input type="checkbox" checked={o.auto} onChange={(e) => setO({ ...o, auto: e.target.checked })} />
        <span>{t('odoo_auto')}</span>
      </label>
      {o.status && <p className={o.connected ? 'muted small' : 'error small'}>{o.status}</p>}
      <div className="row-actions">
        <button className="btn primary" disabled={busy || !o.url || !o.db || !o.login || (!key && !o.has_key)} onClick={save}>{t('odoo_save')}</button>
        {o.has_key && <button className="btn ghost" disabled={busy} onClick={() => call('/employer/odoo/test', {})}>{t('odoo_test')}</button>}
        {o.url && <button className="btn ghost" disabled={busy} onClick={() => call('/employer/odoo', { disconnect: true })}><Unplug size={16} /> {t('odoo_disconnect')}</button>}
      </div>
    </div>
  );
}
