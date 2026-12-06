import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { LogoMark } from '../components/Logo';
import { api, ApiError, track } from '../api';
import { useAuth } from '../auth';
import { useI18n, tr } from '../i18n';
import { changeServerUrl } from '../native';

// Phone number + one-time code. No email, no password (screen C2).
export default function Login() {
  const [params] = useSearchParams();
  useEffect(() => { track('login_start'); }, []);
  const role = (params.get('as') as 'candidate' | 'employer') || 'candidate';
  const next = params.get('next');
  const { refresh } = useAuth();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [step, setStep] = useState<'phone' | 'code' | 'signup'>('phone');
  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [channel, setChannel] = useState<'whatsapp' | 'sms'>('sms');
  const [devCode, setDevCode] = useState('');
  const [name, setName] = useState('');
  const [company, setCompany] = useState('');
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError('');
    try {
      await fn();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : tr('try_again'));
    } finally {
      setBusy(false);
    }
  };

  const done = async () => {
    const me = await refresh();
    if (next) return nav(next, { replace: true });
    if (me?.role === 'employer') return nav('/employer', { replace: true });
    nav(me?.onboarded ? '/me' : '/me/profile?welcome=1', { replace: true });
  };

  const requestCode = () =>
    run(async () => {
      const out = await api<{ phone: string; debug_code?: string; channel?: string }>('/auth/otp/request', { phone, lang: localStorage.getItem('jj_lang') || 'en' });
      setPhone(out.phone);
      setChannel(out.channel === 'whatsapp' ? 'whatsapp' : 'sms');
      setDevCode(out.debug_code || '');
      if (out.debug_code) {
        // Test number (no SMS yet): use the code straight away, no code screen.
        setCode(out.debug_code);
        await check(out.phone, out.debug_code);
      } else {
        setStep('code');
      }
    });

  const check = async (p: string, c: string) => {
    const out = await api<{ needs_signup?: boolean }>('/auth/otp/verify', { phone: p, code: c });
    if (out.needs_signup) setStep('signup');
    else await done();
  };

  const verify = () => run(() => check(phone, code));

  const signup = () =>
    run(async () => {
      await api('/auth/otp/verify', {
        phone, code, role, name, company_name: company, consent, lang: lang === 'ar' ? 'ar_001' : undefined,
        ref: localStorage.getItem('jj-ref') || undefined,
      });
      await done();
    });

  return (
    <div className="studio-login">
      <div className="login-mark"><LogoMark size={92} /></div>
      <h1 className="studio-title">{t('login_title')}<br /><i>{t('login_title2')}</i></h1>
      <p className="lead">{role === 'employer' ? t('login_lead_emp') : t('login_lead')}</p>
      <div className="login-role segmented">
        <Link to={'/login?as=candidate' + (next ? `&next=${encodeURIComponent(next)}` : '')} replace className={'seg-link' + (role === 'candidate' ? ' on' : '')}>{t('im_candidate')}</Link>
        <Link to={'/login?as=employer' + (next ? `&next=${encodeURIComponent(next)}` : '')} replace className={'seg-link' + (role === 'employer' ? ' on' : '')}>{t('im_employer')}</Link>
      </div>
      {step === 'phone' && (
        <form onSubmit={(e) => (e.preventDefault(), requestCode())}>
          <label>
            {t('phone')}
            <input
              type="tel" inputMode="tel" autoComplete="tel" placeholder="+20 100 123 4567"
              value={phone} onChange={(e) => setPhone(e.target.value)} required
            />
          </label>
          <button className="btn whatsapp block" disabled={busy}>{t('send_code')}</button>
          <p className="muted small login-terms">
            {t('agree_prefix')} <Link to="/terms">{t('terms')}</Link> {t('agree_and')} <Link to="/privacy">{t('privacy')}</Link>.
          </p>
        </form>
      )}
      {step === 'code' && (
        <form onSubmit={(e) => (e.preventDefault(), verify())}>
          <p className="muted">
            {t(channel === 'whatsapp' ? 'code_sent_whatsapp' : 'code_sent_sms')} <bdi dir="ltr">{phone}</bdi>
          </p>
          <label>
            {t('code')}
            <input
              inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} required autoFocus
            />
          </label>
          {devCode && <p className="dev-note">{t('dev_code')}: <b>{devCode}</b></p>}
          <button className="btn primary block" disabled={busy || code.length !== 6}>{t('verify')}</button>
          <button type="button" className="link" onClick={() => setStep('phone')}>{t('back')}</button>
        </form>
      )}
      {step === 'signup' && (
        <form onSubmit={(e) => (e.preventDefault(), signup())}>
          {devCode && <p className="dev-note">{t('test_number')}</p>}
          <label>
            {t('your_name')}
            <input value={name} onChange={(e) => setName(e.target.value)} required autoFocus />
          </label>
          {role === 'employer' && (
            <label>
              {t('company_name')}
              <input value={company} onChange={(e) => setCompany(e.target.value)} required />
            </label>
          )}
          {role === 'candidate' && (
            <label className="check">
              <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} required />
              <span>{t('consent')}</span>
            </label>
          )}
          <button className="btn primary block" disabled={busy}>{t('create_account')}</button>
        </form>
      )}
      {error && <p className="error">{error}</p>}
      {changeServerUrl() && !/(^|\.)jabjobs\.com$/.test(location.hostname) && (
        <a className="link small" href={changeServerUrl()!}>{t('change_server')}</a>
      )}
    </div>
  );
}
