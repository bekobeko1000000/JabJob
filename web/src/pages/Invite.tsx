import { useEffect, useState } from 'react';
import { Copy, Gift, Share2, Users } from 'lucide-react';
import { api } from '../api';
import { nativeShare } from '../native';
import { useAuth } from '../auth';
import { useI18n } from '../i18n';
import { PageSkeleton, useToast } from '../components/ui';

export default function Invite() {
  const { t } = useI18n();
  const { me } = useAuth();
  const toast = useToast();
  const [d, setD] = useState<{ code: string; url: string; joined: number } | null>(null);
  useEffect(() => { api('/referral').then(setD); }, []);
  if (!d) return <PageSkeleton />;
  const text = t(me?.role === 'employer' ? 'ref_text_employer' : 'ref_text').replace('{link}', d.url);
  const share = async () => {
    if (await nativeShare({ title: t('invite_friends'), text, url: d.url })) return;
    window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, '_blank');
  };
  return (
    <div className="page narrow-page invite-page">
      <div className="invite-hero">
        <span className="invite-icon"><Gift size={40} /></span>
        <h1 className="page-title">{t('invite_friends')}</h1>
        <p className="muted">{t(me?.role === 'employer' ? 'ref_intro_employer' : 'ref_intro')}</p>
      </div>
      <div className="card ref-card">
        <span className="muted small">{t('your_link')}</span>
        <code dir="ltr">{d.url.replace(/^https?:\/\//, '')}</code>
        <div className="row">
          <button className="btn primary" onClick={share}><Share2 size={17} /> {t('share_link')}</button>
          <button className="btn" onClick={() => navigator.clipboard.writeText(d.url).then(() => toast(t('copied'), 'good'))}><Copy size={17} /> {t('copy_link')}</button>
        </div>
      </div>
      <div className="stat ref-stat">
        <span className="stat-icon good"><Users size={18} /></span>
        <span className="stat-value">{d.joined}</span>
        <span className="stat-label">{t('friends_joined')}</span>
      </div>
    </div>
  );
}
