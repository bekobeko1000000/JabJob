import { Smartphone } from 'lucide-react';
import { inApp } from '../native';
import { useI18n } from '../i18n';

const PACKAGE = 'com.jabjob.app';

/** Android browsers: open this same page in the installed app (without the app, Google Play).
 *  On iPhone Safari shows Apple's own banner for this: see apple-itunes-app in index.html.
 *  Browsers inside other apps ("; wv") can't follow intent: links. */
export function appIntent(): string | null {
  const ua = navigator.userAgent;
  if (inApp() || !/Android/i.test(ua) || /; wv\)/.test(ua)) return null;
  return `intent://${location.host}${location.pathname}${location.search}#Intent;scheme=https;package=${PACKAGE};end`;
}

export default function OpenInApp() {
  const { t } = useI18n();
  const href = appIntent();
  if (!href) return null;
  return (
    <a className="open-in-app" href={href}>
      <Smartphone size={20} />
      <span>{t('open_in_app_ask')}</span>
      <b>{t('open_in_app')}</b>
    </a>
  );
}
