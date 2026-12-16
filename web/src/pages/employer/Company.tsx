import { useEffect, useRef, useState } from 'react';
import { shareOrigin } from '../../native';
import { Link } from 'react-router-dom';
import { BadgeCheck, Camera, ChevronRight, ExternalLink, ImagePlus, ShieldCheck, Trash2, Users } from 'lucide-react';
import { api, ApiError, resizeImage, serverUrl, type Verification } from '../../api';
import { useAuth } from '../../auth';
import { useI18n } from '../../i18n';
import { Avatar, PageSkeleton, useToast } from '../../components/ui';
import OdooConnect from '../../components/OdooConnect';

export interface Company {
  id: number; name: string; slug: string; logo: string | null; about: string; industry: string; size: string;
  website: string; city: string; verified: boolean; top?: boolean; photos: { id: number; url: string; caption: string }[];
  jobs: any[]; hires: number; public_url?: string;
  rating?: { average: number; count: number } | null;
  benefits?: string[]; founded?: number | null; locations?: string;
  social?: { linkedin: string; facebook: string; instagram: string };
  verification?: Verification; followers?: number; following?: boolean;
}
const SIZES = ['1-10', '11-50', '51-200', '201-1000', '1000+'];

export default function CompanyEdit() {
  const { t } = useI18n();
  const { me, refresh } = useAuth();
  const toast = useToast();
  const [c, setC] = useState<Company | null>(null);
  const [busy, setBusy] = useState(false);
  const photoInput = useRef<HTMLInputElement>(null);
  const canEdit = me?.team_role !== 'viewer';
  useEffect(() => { api<Company>('/employer/company').then(setC); }, []);
  if (!c) return <PageSkeleton />;
  const set = (k: keyof Company, v: string) => setC({ ...c, [k]: v });
  const social = c.social || { linkedin: '', facebook: '', instagram: '' };

  const save = async (extra: Record<string, unknown> = {}) => {
    setBusy(true);
    try {
      const out = await api<Company>('/employer/company', {
        name: c.name, about: c.about, industry: c.industry, size: c.size, website: c.website, city: c.city,
        benefits: c.benefits || [], founded: c.founded || 0, locations: c.locations || '', ...social, ...extra,
      });
      setC(out);
      toast(t('saved'), 'good');
      refresh();
    } catch (e) { toast((e as ApiError).message, 'bad'); }
    setBusy(false);
  };
  const pickLogo = async (f?: File) => { if (f) await save({ logo: await resizeImage(f, 600) }); };
  const addPhoto = async (f?: File) => {
    if (!f) return;
    try {
      const o = await api<{ photos: Company['photos'] }>('/employer/company/photos', { image: await resizeImage(f, 1600) });
      setC({ ...c, photos: o.photos });
      toast(t('added'), 'good');
    } catch (e) { toast((e as ApiError).message, 'bad'); }
  };
  const delPhoto = async (id: number) => {
    const o = await api<{ photos: Company['photos'] }>(`/employer/company/photos/${id}/delete`, {});
    setC({ ...c, photos: o.photos });
  };

  return (
    <div className="page company-edit">
      <h1 className="page-title">{t('company_page')}</h1>
      <div className="card profile-card">
        <label className="photo-pick" title={t('change_logo')}>
          <Avatar name={c.name} src={serverUrl(c.logo)} size={72} />
          {canEdit && <span className="photo-cam"><Camera size={16} /></span>}
          {canEdit && <input type="file" accept="image/*" onChange={(e) => pickLogo(e.target.files?.[0])} />}
        </label>
        <div className="profile-card-main">
          <strong className="profile-name">{c.name} {c.verified && <BadgeCheck size={18} className="verified" />}</strong>
          <span className="muted small">{c.verified ? t('verified_company') : t('not_verified_yet')}</span>
        </div>
      </div>

      {c.verification && !c.verified && <VerifyCard v={c.verification} owner={me?.team_role !== 'viewer' && me?.team_role !== 'recruiter'} onChange={(v) => setC({ ...c, verification: v })} />}

      <div className="list-card">
        <Link className="list-row" to={`/c/${c.slug}`}>
          <span className="row-icon info"><ExternalLink size={19} /></span>
          <span className="row-main"><span className="row-title">{t('view_public_page')}</span><span className="row-sub" dir="ltr">{shareOrigin().replace(/^https?:\/\//, '')}/c/{c.slug}</span></span>
          <ChevronRight size={18} className="chev" />
        </Link>
        <Link className="list-row" to="/employer/team">
          <span className="row-icon violet"><Users size={19} /></span>
          <span className="row-main"><span className="row-title">{t('hiring_team')}</span><span className="row-sub">{t('hiring_team_sub')}</span></span>
          <ChevronRight size={18} className="chev" />
        </Link>
      </div>

      <fieldset className="card form-card" disabled={!canEdit}>
        <label>{t('company_name')}<input value={c.name} onChange={(e) => set('name', e.target.value)} /></label>
        <label>{t('about_company')}<textarea rows={5} value={c.about} placeholder={t('about_company_ph')} onChange={(e) => set('about', e.target.value)} /></label>
        <div className="two-col">
          <label>{t('industry')}<input value={c.industry} placeholder={t('industry_ph')} onChange={(e) => set('industry', e.target.value)} /></label>
          <label>{t('company_size')}
            <select value={c.size} onChange={(e) => set('size', e.target.value)}>
              <option value="">—</option>
              {SIZES.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </label>
        </div>
        <div className="two-col">
          <label>{t('city')}<input value={c.city} onChange={(e) => set('city', e.target.value)} /></label>
          <label>{t('website')}<input dir="ltr" type="url" value={c.website} placeholder="https://" onChange={(e) => set('website', e.target.value)} /></label>
        </div>
        <div className="two-col">
          <label>{t('founded')}<input type="number" min={1800} max={2100} value={c.founded || ''} onChange={(e) => setC({ ...c, founded: +e.target.value || null })} /></label>
          <label>{t('locations')}<input value={c.locations || ''} placeholder={t('locations_ph')} onChange={(e) => set('locations', e.target.value)} /></label>
        </div>
        <label>{t('benefits')} <span className="muted small">{t('one_per_line')}</span>
          <textarea rows={3} value={(c.benefits || []).join('\n')} placeholder={t('benefits_ph')} onChange={(e) => setC({ ...c, benefits: e.target.value.split('\n') })} />
        </label>
        <div className="two-col">
          {(['linkedin', 'facebook', 'instagram'] as const).map((k) => (
            <label key={k}>{k[0].toUpperCase() + k.slice(1)}<input dir="ltr" type="url" placeholder="https://" value={social[k]} onChange={(e) => setC({ ...c, social: { ...social, [k]: e.target.value } })} /></label>
          ))}
        </div>
        {canEdit && <button className="btn primary block" disabled={busy} onClick={() => save({ benefits: (c.benefits || []).filter((b) => b.trim()) })}>{t('save')}</button>}
      </fieldset>

      <h4 className="section-label">{t('company_photos')}</h4>
      <p className="muted small">{t('company_photos_note')}</p>
      <div className="portfolio-grid">
        {c.photos.map((p) => (
          <div key={p.id} className="portfolio-item">
            <img src={serverUrl(p.url)} alt="" loading="lazy" />
            {canEdit && <button className="portfolio-del" onClick={() => delPhoto(p.id)} aria-label={t('delete')}><Trash2 size={14} /></button>}
          </div>
        ))}
        {canEdit && c.photos.length < 12 && (
          <button className="portfolio-add photo-add" onClick={() => photoInput.current?.click()}>
            <ImagePlus size={26} /><span>{t('add_photo')}</span>
          </button>
        )}
      </div>
      <input ref={photoInput} type="file" accept="image/*" hidden onChange={(e) => addPhoto(e.target.files?.[0])} />

      {me?.team_role === 'owner' && <OdooConnect />}
    </div>
  );
}

/** Company verification: commercial register number, an optional document photo and company email. */
function VerifyCard({ v, owner, onChange }: { v: Verification; owner: boolean; onChange: (v: Verification) => void }) {
  const { t } = useI18n();
  const toast = useToast();
  const [cr, setCr] = useState(v.cr_number || '');
  const [email, setEmail] = useState(v.email || '');
  const [doc, setDoc] = useState('');
  const [busy, setBusy] = useState(false);
  const send = async () => {
    setBusy(true);
    try {
      const out = await api<{ verification: Verification }>('/employer/verification', { cr_number: cr, email, document: doc || undefined });
      onChange(out.verification);
      toast(t('verify_sent'), 'good');
    } catch (e) { toast((e as ApiError).message, 'bad'); }
    setBusy(false);
  };
  const readFile = (f?: File) => {
    if (!f) return;
    if (f.type.startsWith('image/')) { resizeImage(f, 1800).then(setDoc); return; }
    const r = new FileReader();
    r.onload = () => setDoc(String(r.result));
    r.readAsDataURL(f);
  };
  return (
    <div className="card verify-card" id="verify">
      <h3><ShieldCheck size={18} className="ico" /> {t('verify_company')}</h3>
      {v.state === 'pending' ? (
        <p className="small">{t('verify_pending')}</p>
      ) : (
        <>
          <p className="small muted">{v.required ? t('verify_required') : t('verify_optional')}</p>
          {v.state === 'rejected' && <p className="error small">{t('verify_rejected')}{v.note ? `: ${v.note}` : ''}</p>}
          {owner ? (
            <>
              <label>{t('cr_number')}<input value={cr} onChange={(e) => setCr(e.target.value)} /></label>
              <label>{t('company_email')}<input type="email" dir="ltr" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
              <label>{t('cr_document')} <span className="muted small">{t('optional')}</span>
                <input type="file" accept="image/*,application/pdf" onChange={(e) => readFile(e.target.files?.[0])} />
              </label>
              <button className="btn primary" disabled={busy || !cr.trim()} onClick={send}>{t('send_for_check')}</button>
            </>
          ) : <p className="small">{t('verify_owner_only')}</p>}
        </>
      )}
    </div>
  );
}
