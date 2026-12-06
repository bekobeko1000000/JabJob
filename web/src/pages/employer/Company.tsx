import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { BadgeCheck, Camera, ChevronRight, ExternalLink, ImagePlus, Trash2, Users } from 'lucide-react';
import { api, ApiError, resizeImage, serverUrl } from '../../api';
import { useAuth } from '../../auth';
import { useI18n } from '../../i18n';
import { Avatar, PageSkeleton, useToast } from '../../components/ui';

export interface Company {
  id: number; name: string; slug: string; logo: string | null; about: string; industry: string; size: string;
  website: string; city: string; verified: boolean; top?: boolean; photos: { id: number; url: string; caption: string }[];
  jobs: any[]; hires: number; public_url?: string;
  rating?: { average: number; count: number } | null;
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

  const save = async (extra: Record<string, unknown> = {}) => {
    setBusy(true);
    try {
      const out = await api<Company>('/employer/company', {
        name: c.name, about: c.about, industry: c.industry, size: c.size, website: c.website, city: c.city, ...extra,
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

      <div className="list-card">
        <Link className="list-row" to={`/c/${c.slug}`}>
          <span className="row-icon info"><ExternalLink size={19} /></span>
          <span className="row-main"><span className="row-title">{t('view_public_page')}</span><span className="row-sub" dir="ltr">{location.host}/c/{c.slug}</span></span>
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
        {canEdit && <button className="btn primary block" disabled={busy} onClick={() => save()}>{t('save')}</button>}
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
    </div>
  );
}
