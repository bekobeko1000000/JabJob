import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ConsentChecks, REQUIRED, type Purpose } from '../components/Consent';
import { LogoMark } from '../components/Logo';
import { api, ApiError, track, type Job } from '../api';
import JobLine from '../components/JobLine';
import PasteLink from '../components/PasteLink';
import { useAuth } from '../auth';
import { useI18n, tr } from '../i18n';
import { clearLoginDraft, loginDraft, saveLoginDraft } from '../loginDraft';
import { changeServerUrl } from '../native';

// Phone number + one-time code, or a confirmed email + code. No passwords (screen C2).
export default function Login() {
  const [params] = useSearchParams();
  useEffect(() => { track('login_start'); }, []);
  const role = (params.get('as') as 'candidate' | 'employer') || 'candidate';
  // Picked on purpose (a tab, a button or a job link), not just the default tab
  const asked = params.get('as') ? role : undefined;
  const next = params.get('next');
  // Came from a job link: say which job, so they know what they are signing in for
  const jobToken = role === 'candidate' ? next?.match(/^\/j\/([\w-]+)/)?.[1] : undefined;
  const [job, setJob] = useState<Job | null>(null);
  useEffect(() => {
    setJob(null);
    if (jobToken) api<{ job: Job }>(`/public/jobs/${jobToken}`).then((o) => setJob(o.job)).catch(() => undefined);
  }, [jobToken]);
  const { refresh } = useAuth();
  const { t, lang } = useI18n();
  const nav = useNavigate();
  // Back from reading the code in WhatsApp, and the phone had dropped this page
  const [draft] = useState(() => {
    const d = loginDraft();
    return d && d.as === params.get('as') && d.next === next ? d : null;
  });
  const [step, setStep] = useState<'phone' | 'code' | 'signup' | 'other' | 'email' | 'email_code'>(draft ? 'code' : 'phone');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState(draft?.phone || '');
  const [code, setCode] = useState('');
  const [channel, setChannel] = useState<'whatsapp' | 'sms'>(draft?.channel || 'sms');
  const [devCode, setDevCode] = useState('');
  // "Didn't get it?": after a short wait, send again or (when set up) by SMS instead
  const [smsAvailable, setSmsAvailable] = useState(!!draft?.smsAvailable);
  const [wait, setWait] = useState(0);
  useEffect(() => {
    if (wait <= 0) return;
    const id = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(id);
  }, [wait]);
  const [name, setName] = useState('');
  const [company, setCompany] = useState('');
  const [consents, setConsents] = useState<Partial<Record<Purpose, boolean>>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  // Say that something is happening, and show a failure even when the keyboard has pushed the top of
  // the form off the screen
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    setSlow(false);
    if (!busy) return;
    const id = setTimeout(() => setSlow(true), 6000);
    return () => clearTimeout(id);
  }, [busy]);
  const errorLine = useRef<HTMLParagraphElement>(null);
  useEffect(() => { if (error) errorLine.current?.scrollIntoView({ block: 'center' }); }, [error]);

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
    clearLoginDraft();
    const me = await refresh();
    if (next) return nav(next, { replace: true });
    if (me?.role === 'employer') return nav('/employer', { replace: true });
    nav(me?.onboarded ? '/me' : '/me/profile?welcome=1', { replace: true });
  };

  const requestCode = (via?: 'sms') =>
    run(async () => {
      const out = await api<{ phone: string; debug_code?: string; channel?: string; sms_available?: boolean; resend_after?: number }>(
        '/auth/otp/request', { phone, lang: localStorage.getItem('jj_lang') || 'en', channel: via });
      setPhone(out.phone);
      setChannel(out.channel === 'whatsapp' ? 'whatsapp' : 'sms');
      setSmsAvailable(!!out.sms_available);
      setWait(out.resend_after || 30);
      setCode('');
      setDevCode(out.debug_code || '');
      if (out.debug_code) {
        // Test number (no SMS yet): use the code straight away, no code screen.
        setCode(out.debug_code);
        await check(out.phone, out.debug_code);
      } else {
        saveLoginDraft({
          phone: out.phone, channel: out.channel === 'whatsapp' ? 'whatsapp' : 'sms', smsAvailable: !!out.sms_available,
          as: params.get('as'), next,
        });
        setStep('code');
      }
    });

  const check = async (p: string, c: string) => {
    const out = await api<{ needs_signup?: boolean; other_side?: string }>('/auth/otp/verify', { phone: p, code: c, role: asked });
    if (out.needs_signup) setStep('signup');
    else if (out.other_side) { clearLoginDraft(); setStep('other'); } // one number, one side
    else await done();
  };

  const verify = () => run(() => check(phone, code));

  // Sign in with a confirmed email (added in Account). New accounts still start with a phone.
  const requestEmail = () =>
    run(async () => {
      const out = await api<{ debug_code?: string }>('/auth/email/request', { email, lang: localStorage.getItem('jj_lang') || 'en' });
      setDevCode(out.debug_code || '');
      setCode(out.debug_code || '');
      setStep('email_code');
    });
  const verifyEmail = () =>
    run(async () => {
      await api('/auth/email/verify', { email, code });
      await done();
    });

  const signup = () =>
    run(async () => {
      await api('/auth/otp/verify', {
        phone, code, role, name, company_name: company, consents, consent: !!consents.video, lang: lang === 'ar' ? 'ar_001' : undefined,
        ref: localStorage.getItem('jj-ref') || undefined,
      });
      await done();
    });

  // They came with the "wrong" number: sign in where it is registered
  const useMySide = () =>
    run(async () => {
      await api('/auth/otp/verify', { phone, code });
      await refresh();
      nav(role === 'candidate' ? '/employer' : '/me', { replace: true });
    });

  const filling = step === 'code' || step === 'signup' || step === 'email_code';

  return (
    <div className={'studio-login' + (filling ? ' filling' : '')}>
      <div className="login-mark"><LogoMark size={92} /></div>
      {!filling && (
        <>
          <h1 className="studio-title">{t('login_title')}<br /><i>{t('login_title2')}</i></h1>
          <p className="lead">{role === 'employer' ? t('login_lead_emp') : t('login_lead')}</p>
        </>
      )}
      {job && <JobLine title={job.title} employer={job.employer} />}
      {/* A job link is for candidates: nothing to choose. Later steps are past the choice. */}
      {!filling && !jobToken && <div className="login-role segmented">
        <Link to={'/login?as=candidate' + (next ? `&next=${encodeURIComponent(next)}` : '')} replace onClick={() => setStep('phone')} className={'seg-link' + (role === 'candidate' ? ' on' : '')}>{t('im_candidate')}</Link>
        <Link to={'/login?as=employer' + (next ? `&next=${encodeURIComponent(next)}` : '')} replace onClick={() => setStep('phone')} className={'seg-link' + (role === 'employer' ? ' on' : '')}>{t('im_employer')}</Link>
      </div>}
      {step === 'phone' && role === 'candidate' && !jobToken && <PasteLink />}
      {error && <p className="error" role="alert" ref={errorLine}>{error}</p>}
      {step === 'phone' && (
        <form onSubmit={(e) => (e.preventDefault(), requestCode())}>
          <label>
            {t('phone')}
            <input
              type="tel" inputMode="tel" autoComplete="tel" placeholder="+20 100 123 4567"
              value={phone} onChange={(e) => setPhone(e.target.value)} required
            />
          </label>
          <button className="btn whatsapp block" disabled={busy}>{t(busy ? 'sending_code' : 'send_code')}</button>
          {slow && <p className="muted small" role="status">{t('still_trying')}</p>}
          <button type="button" className="link email-login" onClick={() => { setError(''); setCode(''); setStep('email'); }}>{t('login_with_email')}</button>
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
          {slow && <p className="muted small" role="status">{t('still_trying')}</p>}
          <div className="resend-row">
            {wait > 0 ? (
              <span className="muted small">{t('resend_in')} {wait}s</span>
            ) : (
              <>
                <span className="muted small">{t('no_code')}</span>
                <button type="button" className="link" disabled={busy} onClick={() => requestCode()}>{t('send_again')}</button>
                {smsAvailable && (
                  <button type="button" className="link" disabled={busy} onClick={() => requestCode('sms')}>{t('send_by_sms')}</button>
                )}
              </>
            )}
          </div>
          <button type="button" className="link" onClick={() => { clearLoginDraft(); setStep('phone'); }}>{t('back')}</button>
        </form>
      )}
      {step === 'email' && (
        <form onSubmit={(e) => (e.preventDefault(), requestEmail())}>
          <label>
            {t('email')}
            <input type="email" autoComplete="email" dir="ltr" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus />
          </label>
          <p className="muted small">{t('login_email_help')}</p>
          <button className="btn primary block" disabled={busy}>{t(busy ? 'sending_code' : 'send_code')}</button>
          {slow && <p className="muted small" role="status">{t('still_trying')}</p>}
          <button type="button" className="link" onClick={() => setStep('phone')}>{t('login_with_phone')}</button>
        </form>
      )}
      {step === 'email_code' && (
        <form onSubmit={(e) => (e.preventDefault(), verifyEmail())}>
          <p className="muted">{t('code_sent_email')} <bdi dir="ltr">{email}</bdi></p>
          <label>
            {t('code')}
            <input inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} required autoFocus />
          </label>
          {devCode && <p className="dev-note">{t('dev_code')}: <b>{devCode}</b></p>}
          <button className="btn primary block" disabled={busy || code.length !== 6}>{t('verify')}</button>
          {slow && <p className="muted small" role="status">{t('still_trying')}</p>}
          <button type="button" className="link" onClick={() => setStep('email')}>{t('back')}</button>
        </form>
      )}
      {step === 'other' && (
        <div className="other-number">
          <p><b>{t(role === 'candidate' ? 'number_is_employer' : 'number_is_candidate')}</b></p>
          <p className="muted">{t(role === 'candidate' ? 'number_is_employer_help' : 'number_is_candidate_help')}</p>
          <button className="btn primary block" onClick={() => { setPhone(''); setCode(''); setStep('phone'); }}>{t('use_other_number')}</button>
          <button className="link" disabled={busy} onClick={useMySide}>{t(role === 'candidate' ? 'back_to_employer' : 'back_to_candidate')}</button>
        </div>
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
          <ConsentChecks purposes={[...REQUIRED[role], 'marketing']} required={REQUIRED[role]}
            value={consents} onChange={setConsents} />
          <button className="btn primary block" disabled={busy}>{t('create_account')}</button>
          {slow && <p className="muted small" role="status">{t('still_trying')}</p>}
        </form>
      )}
      {changeServerUrl() && !/(^|\.)jabjobs\.com$/.test(location.hostname) && (
        <a className="link small" href={changeServerUrl()!}>{t('change_server')}</a>
      )}
    </div>
  );
}
