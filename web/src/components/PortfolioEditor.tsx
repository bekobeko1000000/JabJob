import { useRef, useState } from 'react';
import { Award, ExternalLink, Image as ImageIcon, Link2, Plus, Trash2 } from 'lucide-react';
import { api, resizeImage, serverUrl, type PortfolioItem } from '../api';
import { useI18n } from '../i18n';
import { useToast } from './ui';

/** Photos of work, certificates and links: a CV-free portfolio. */
export default function PortfolioEditor({ items, onChange }: { items: PortfolioItem[]; onChange: (x: PortfolioItem[]) => void }) {
  const { t } = useI18n();
  const toast = useToast();
  const [kind, setKind] = useState<PortfolioItem['kind'] | null>(null);
  const [title, setTitle] = useState('');
  const [url, setUrl] = useState('');
  const [image, setImage] = useState('');
  const [busy, setBusy] = useState(false);
  const file = useRef<HTMLInputElement>(null);

  const reset = () => {
    setKind(null);
    setTitle('');
    setUrl('');
    setImage('');
  };
  const add = async () => {
    setBusy(true);
    try {
      const out = await api<{ portfolio: PortfolioItem[] }>('/candidate/portfolio', { kind, title, url, image });
      onChange(out.portfolio);
      toast(t('added'));
      reset();
    } catch (e: any) {
      toast(e.message, 'bad');
    } finally {
      setBusy(false);
    }
  };
  const del = async (id: number) => {
    const out = await api<{ portfolio: PortfolioItem[] }>(`/candidate/portfolio/${id}/delete`, {});
    onChange(out.portfolio);
  };

  return (
    <div className="portfolio">
      <div className="portfolio-grid">
        {items.map((i) => (
          <div key={i.id} className="portfolio-item">
            {i.image_url ? (
              <img src={serverUrl(i.image_url)} alt={i.title} loading="lazy" />
            ) : (
              <a className="portfolio-link" href={i.url || '#'} target="_blank" rel="noreferrer"><ExternalLink size={26} /></a>
            )}
            <span className="portfolio-title">{i.kind === 'certificate' && <Award size={13} />} {i.title}</span>
            <button className="portfolio-del" onClick={() => del(i.id)} aria-label={t('delete')}><Trash2 size={14} /></button>
          </div>
        ))}
        {items.length < 12 && !kind && (
          <div className="portfolio-add">
            <button onClick={() => setKind('photo')}><ImageIcon size={20} /> {t('pf_photo')}</button>
            <button onClick={() => setKind('certificate')}><Award size={20} /> {t('pf_certificate')}</button>
            <button onClick={() => setKind('link')}><Link2 size={20} /> {t('pf_link')}</button>
          </div>
        )}
      </div>
      {kind && (
        <div className="card portfolio-form">
          <label>
            {t('pf_title')}
            <input value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)}
              placeholder={t(kind === 'certificate' ? 'pf_title_cert' : kind === 'link' ? 'pf_title_link' : 'pf_title_photo')} />
          </label>
          {kind === 'link' ? (
            <label>
              {t('pf_url')}
              <input value={url} dir="ltr" type="url" placeholder="https://" onChange={(e) => setUrl(e.target.value)} />
            </label>
          ) : (
            <>
              <input ref={file} type="file" accept="image/*" hidden onChange={async (e) => {
                const f = e.target.files?.[0];
                if (f) setImage(await resizeImage(f, 1600).catch(() => ''));
              }} />
              {image ? <img className="pf-preview" src={image} alt="" /> : (
                <button className="btn block" onClick={() => file.current?.click()}><Plus size={16} /> {t('pf_choose')}</button>
              )}
            </>
          )}
          <div className="row">
            <button className="btn primary" disabled={busy || !title.trim() || (kind === 'link' ? !url : !image)} onClick={add}>{t('add')}</button>
            <button className="btn ghost" onClick={reset}>{t('cancel')}</button>
          </div>
        </div>
      )}
    </div>
  );
}
