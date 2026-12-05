import { Link, Navigate } from 'react-router-dom';
import { useAuth } from '../auth';
import { useI18n } from '../i18n';
import { Logo } from '../components/Logo';

export default function Landing() {
  const { me } = useAuth();
  const { t } = useI18n();
  if (me) return <Navigate to={me.role === 'employer' ? '/employer' : '/me'} replace />;
  return (
    <div className="landing">
      <div className="brand-hero"><Logo width={170} className="animated" /></div>
      <h1>{t('tagline')}</h1>
      <p className="lead">
        Record a short skill video instead of a CV. Employers swipe, shortlist, ask follow-up questions on video and
        invite the best to round 2.
      </p>
      <div className="choice">
        <Link to="/login?as=candidate" className="choice-card">
          <span className="emoji">🎥</span>
          <strong>{t('im_candidate')}</strong>
          <span className="muted">Record your Vesume with a teleprompter</span>
        </Link>
        <Link to="/login?as=employer" className="choice-card">
          <span className="emoji">🤝</span>
          <strong>{t('im_employer')}</strong>
          <span className="muted">Describe the job in a chat and swipe through videos</span>
        </Link>
      </div>
      <p><Link to="/jobs" className="btn block">🔎 {t('browse_jobs')}</Link></p>
      <p className="center small muted legal-links">
        <Link to="/privacy">{t('privacy')}</Link> · <Link to="/terms">{t('terms')}</Link>
      </p>
    </div>
  );
}
