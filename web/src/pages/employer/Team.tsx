import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronLeft, Clock, UserPlus, X } from 'lucide-react';
import { api, ApiError, serverUrl } from '../../api';
import { useI18n, type Key } from '../../i18n';
import { Avatar, PageSkeleton, useToast } from '../../components/ui';

type Role = 'owner' | 'recruiter' | 'viewer';
interface TeamData {
  me: { id: number; role: Role };
  members: { id: number; name: string; phone: string; photo: string | null; role: Role; me: boolean }[];
  invites: { id: number; phone: string; name: string; role: Role }[];
}
const ROLES: Role[] = ['owner', 'recruiter', 'viewer'];

export default function Team() {
  const { t } = useI18n();
  const toast = useToast();
  const [d, setD] = useState<TeamData | null>(null);
  const [phone, setPhone] = useState('');
  const [name, setName] = useState('');
  const [role, setRole] = useState<Role>('recruiter');
  const [busy, setBusy] = useState(false);
  useEffect(() => { api<TeamData>('/employer/team').then(setD); }, []);
  if (!d) return <PageSkeleton />;
  const owner = d.me.role === 'owner';
  const call = async (path: string, payload: unknown, ok?: string) => {
    setBusy(true);
    try {
      setD(await api<TeamData>(path, payload));
      if (ok) toast(ok, 'good');
      return true;
    } catch (e) { toast((e as ApiError).message, 'bad'); return false; } finally { setBusy(false); }
  };
  const invite = async () => {
    if (await call('/employer/team/invite', { phone, name, role }, t('invite_sent'))) { setPhone(''); setName(''); }
  };
  const roleName = (r: Role) => t(('role_' + r) as Key);

  return (
    <div className="page team-page">
      <div className="page-head">
        <Link to="/employer/company" className="icon-btn" aria-label={t('back')}><ChevronLeft size={22} className="flip-rtl" /></Link>
        <h1 className="page-title">{t('hiring_team')}</h1>
      </div>
      <p className="muted">{t('team_roles_note')}</p>
      <div className="list-card">
        {d.members.map((m) => (
          <div key={m.id} className="list-row team-row">
            <Avatar name={m.name} src={serverUrl(m.photo)} size={40} />
            <span className="row-main">
              <span className="row-title">{m.name}{m.me ? ` (${t('you')})` : ''}</span>
              <span className="row-sub" dir="ltr">{m.phone}</span>
            </span>
            {owner && !m.me ? (
              <>
                <select value={m.role} disabled={busy} onChange={(e) => call(`/employer/team/${m.id}`, { role: e.target.value }, t('saved'))}>
                  {ROLES.map((r) => <option key={r} value={r}>{roleName(r)}</option>)}
                </select>
                <button className="icon-btn" aria-label={t('remove')} disabled={busy}
                  onClick={() => confirm(t('remove_member_q').replace('{name}', m.name)) && call(`/employer/team/${m.id}`, { remove: true }, t('deleted'))}>
                  <X size={18} />
                </button>
              </>
            ) : <span className="tag">{roleName(m.role)}</span>}
          </div>
        ))}
        {d.invites.map((i) => (
          <div key={'i' + i.id} className="list-row team-row pending">
            <span className="row-icon warn"><Clock size={19} /></span>
            <span className="row-main">
              <span className="row-title">{i.name || i.phone}</span>
              <span className="row-sub">{t('invite_pending')} · {roleName(i.role)}</span>
            </span>
            {owner && <button className="icon-btn" aria-label={t('cancel')} onClick={() => call(`/employer/team/invites/${i.id}/cancel`, {})}><X size={18} /></button>}
          </div>
        ))}
      </div>

      {owner && (
        <div className="card form-card invite-card">
          <h3><UserPlus size={19} /> {t('invite_member')}</h3>
          <label>{t('phone')}<input dir="ltr" type="tel" inputMode="tel" placeholder="+20 10..." value={phone} onChange={(e) => setPhone(e.target.value)} /></label>
          <label>{t('name_optional')}<input value={name} onChange={(e) => setName(e.target.value)} /></label>
          <div className="segmented role-seg">
            {(['recruiter', 'viewer', 'owner'] as Role[]).map((r) => (
              <button key={r} className={role === r ? 'on' : ''} onClick={() => setRole(r)}>{roleName(r)}</button>
            ))}
          </div>
          <p className="muted small">{t(('role_' + role + '_note') as Key)}</p>
          <button className="btn primary block" disabled={busy || phone.replace(/\D/g, '').length < 8} onClick={invite}>{t('send_invite')}</button>
        </div>
      )}
    </div>
  );
}
