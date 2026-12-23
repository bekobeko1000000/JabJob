import { useState } from 'react';
import { Check, Smartphone } from 'lucide-react';
import { inApp } from '../native';
import { useI18n } from '../i18n';
import { copyText } from '../text';

const PACKAGE = 'com.jabjob.app';
const APP_STORE = 'https://apps.apple.com/app/id6843769173';

/** Android browsers: open this same page in the installed app (without the app, Google Play).
 *  Browsers inside other apps ("; wv") can't follow intent: links. */
export function appIntent(): string | null {
  const ua = navigator.userAgent;
  if (inApp() || !/Android/i.test(ua) || /; wv\)/.test(ua)) return null;
  return `intent://${location.host}${location.pathname}${location.search}#Intent;scheme=https;package=${PACKAGE};end`;
}

const isIphoneBrowser = () => !inApp() && /iPhone|iPad|iPod/.test(navigator.userAgent);

export default function OpenInApp() {
  const { t } = useI18n();
  const href = appIntent();
  if (href) {
    return (
      <a className="open-in-app" href={href}>
        <Smartphone size={20} />
        <span>{t('open_in_app_ask')}</span>
        <b>{t('open_in_app')}</b>
      </a>
    );
  }
  return isIphoneBrowser() ? <IphoneSteps /> : null;
}

/** iPhone: a web page can't start app versions before 1.0.2 (no universal links or URL scheme),
 *  and Safari may not show Apple's banner (apple-itunes-app in index.html). So: copy the link, open
 *  the app from its App Store page, and paste the link there (PasteLink). */
function IphoneSteps() {
  const { t } = useI18n();
  const [copied, setCopied] = useState<boolean | null>(null);
  const link = location.href;
  if (copied === null) {
    return (
      <button type="button" className="open-in-app" onClick={() => copyText(link).then(setCopied)}>
        <Smartphone size={20} />
        <span>{t('open_in_app_ask')}</span>
        <b>{t('open_in_app')}</b>
      </button>
    );
  }
  return (
    <div className="card soft-card open-steps" role="status">
      {copied
        ? <strong><Check size={18} className="ico" /> {t('app_link_copied')}</strong>
        : <><strong>{t('app_link_copy_this')}</strong><p className="link-text" dir="ltr">{link}</p></>}
      <ol className="small">
        <li>{t('app_step_store')}</li>
        <li>{t('app_step_paste')}</li>
      </ol>
      <a className="btn block" href={APP_STORE}>{t('app_open_store')}</a>
      <p className="small muted">{t('app_or_here')}</p>
    </div>
  );
}
