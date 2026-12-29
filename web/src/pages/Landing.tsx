import { useState } from 'react';
import { Link, Navigate } from 'react-router-dom';
import {
  ArrowRight, Briefcase, CalendarCheck, Hand, MessageCircle, QrCode, Search, Sparkles, Video, Zap,
} from 'lucide-react';
import { useAuth } from '../auth';
import { interruptedLogin } from '../loginDraft';
import { useI18n, type Key } from '../i18n';
import { Logo } from '../components/Logo';
import { PageSkeleton } from '../components/ui';
import PasteLink from '../components/PasteLink';
import WelcomeTour, { tourDone } from '../components/WelcomeTour';

const STEPS: Record<'candidate' | 'employer', [typeof Video, Key, Key][]> = {
  candidate: [
    [Video, 'how_c1', 'how_c1_text'],
    [Zap, 'how_c2', 'how_c2_text'],
    [CalendarCheck, 'how_c3', 'how_c3_text'],
  ],
  employer: [
    [MessageCircle, 'how_e1', 'how_e1_text'],
    [QrCode, 'how_e2', 'how_e2_text'],
    [Hand, 'how_e3', 'how_e3_text'],
  ],
};

export default function Landing() {
  const { me, known } = useAuth();
  // The server can't be reached: don't show a signed-in person the page for new visitors
  return me || known ? <Start /> : <PageSkeleton />;
}

function Start() {
  const { me } = useAuth();
  const { t } = useI18n();
  const [side, setSide] = useState<'candidate' | 'employer'>('candidate');
  const [tour, setTour] = useState(() => !tourDone() && !me);
  const [resume] = useState(() => (me ? null : interruptedLogin()));
  if (me) return <Navigate to={me.role === 'employer' ? '/employer' : '/me'} replace />;
  if (resume) return <Navigate to={resume} replace />;
  if (tour) return <WelcomeTour onDone={() => setTour(false)} />;
  return (
    <div className="landing">
      <section className="hero">
        <div className="brand-hero"><Logo width={150} className="animated" /></div>
        <span className="pill"><Sparkles size={14} /> {t('hero_pill')}</span>
        <h1>{t('tagline')}</h1>
        <p className="lead">{t('landing_lead')}</p>
        <PasteLink />
        <div className="choice">
          <Link to="/login?as=candidate" className="choice-card">
            <span className="choice-icon brand"><Video size={26} /></span>
            <strong>{t('im_candidate')}</strong>
            <span className="muted">{t('landing_cand_sub')}</span>
            <ArrowRight size={18} className="choice-go" />
          </Link>
          <Link to="/login?as=employer" className="choice-card">
            <span className="choice-icon violet"><Briefcase size={26} /></span>
            <strong>{t('im_employer')}</strong>
            <span className="muted">{t('landing_emp_sub')}</span>
            <ArrowRight size={18} className="choice-go" />
          </Link>
        </div>
        <Link to="/jobs" className="btn ghost"><Search size={18} /> {t('browse_jobs')}</Link>
      </section>

      <section className="how">
        <h2>{t('how_it_works')}</h2>
        <div className="segmented">
          <button className={side === 'candidate' ? 'on' : ''} onClick={() => setSide('candidate')}>{t('for_candidates')}</button>
          <button className={side === 'employer' ? 'on' : ''} onClick={() => setSide('employer')}>{t('for_employers')}</button>
        </div>
        <div className="how-steps">
          {STEPS[side].map(([Icon, title, text], n) => (
            <div className="how-step" key={title}>
              <span className="how-num">{n + 1}</span>
              <Icon size={26} />
              <h3>{t(title)}</h3>
              <p className="muted">{t(text)}</p>
            </div>
          ))}
        </div>
      </section>

      <p className="center small muted legal-links">
        <Link to="/privacy">{t('privacy')}</Link> · <Link to="/terms">{t('terms')}</Link>
      </p>
    </div>
  );
}
