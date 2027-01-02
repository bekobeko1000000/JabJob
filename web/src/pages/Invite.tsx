import { useEffect, useState } from 'react';
import { Copy, Gift, Share2, Sparkles, Users } from 'lucide-react';
import { api } from '../api';
import { nativeShare } from '../native';
import { useAuth } from '../auth';
import { useI18n } from '../i18n';
import { PageSkeleton, useToast } from '../components/ui';
import { copyText } from '../text';

interface Referral {
  code: string; url: string; joined: number;
  earned?: { featured_days: number; unlocks: number; free_months: number; rewarded: number };
  rewards?: { cand_vesume_days: number; cand_employer_days: number; cand_payment_days: number; emp_unlocks: number; welcome_unlocks: number; emp_free_months: number };
}

export default function Invite() {
  const { t } = useI18n();
  const { me } = useAuth();
  const toast = useToast();
  const [d, setD] = useState<Referral | null>(null);
  useEffect(() => { api('/referral').then(setD); }, []);
  if (!d) return <PageSkeleton />;
  const employer = me?.role === 'employer';
  const e = d.earned;
  const parts = e ? [
    e.featured_days ? t('ref_earned_days').replace('{n}', String(e.featured_days)) : '',
    e.unlocks ? t('ref_earned_unlocks').replace('{n}', String(e.unlocks)) : '',
    e.free_months ? t('ref_earned_months').replace('{n}', String(e.free_months)) : '',
  ].filter(Boolean) : [];
  const earnedText = parts.length ? parts.join(' · ') : t('ref_earned_none');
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
          <button className="btn" onClick={() => copyText(d.url).then((ok) => toast(t(ok ? 'copied' : 'copy_failed'), ok ? 'good' : 'bad'))}><Copy size={17} /> {t('copy_link')}</button>
        </div>
      </div>
      <div className="stat ref-stat">
        <span className="stat-icon good"><Users size={18} /></span>
        <span className="stat-value">{d.joined}</span>
        <span className="stat-label">{t('friends_joined')}</span>
      </div>
      {d.rewards && (
        <div className="card ref-rewards">
          <h3><Sparkles size={18} /> {t('ref_how')}</h3>
          <ul className="ref-list">
            {employer ? (
              <>
                <li>{t('ref_e_employer').replace('{n}', String(d.rewards.emp_unlocks)).replace('{w}', String(d.rewards.welcome_unlocks))}</li>
                <li>{t('ref_e_payment').replace('{n}', String(d.rewards.emp_free_months))}</li>
              </>
            ) : (
              <>
                <li>{t('ref_c_vesume').replace('{n}', String(d.rewards.cand_vesume_days))}</li>
                <li>{t('ref_c_employer').replace('{n}', String(d.rewards.cand_employer_days))}</li>
                <li>{t('ref_c_payment').replace('{n}', String(d.rewards.cand_payment_days))}</li>
              </>
            )}
          </ul>
          {!employer && <p className="muted small">{t('ref_featured_note')}</p>}
          <div className="ref-earned">
            <span className="muted small">{t('ref_earned')}</span>
            <strong>{earnedText}</strong>
          </div>
        </div>
      )}
    </div>
  );
}
