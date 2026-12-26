import { useCallback, useEffect, useRef, useState } from 'react';
import { Logo } from './Logo';
import { useI18n } from '../i18n';
import { changeServerUrl, DEFAULT_SERVER, openServer, savedServer, serverAnswers } from '../native';

const LOGO_MS = 1900; // the logo animation
const PUSH_MS = 15000; // the "allow notifications?" question is optional: don't wait for it for ever
const PAGE_MS = 20000; // the server answered, but its page still hasn't opened
const AGAIN_MS = 10000;

const wait = (ms: number) => new Promise<undefined>((r) => setTimeout(() => r(undefined), ms));

/** Start of the installed app: the logo, then the server's pages. When the server doesn't answer
 *  it says so, offers "Try again" and keeps checking by itself. */
export default function Opening({ ready, link }: { ready: Promise<void>; link: (() => Promise<string | null>) | null }) {
  const { t } = useI18n();
  const [view, setView] = useState<'logo' | 'waiting' | 'failed'>('logo');
  const target = useRef(''); // set once we have left for the server's pages
  const busy = useRef(false);

  const go = useCallback(async (first: boolean) => {
    if (busy.current) return;
    busy.current = true;
    const [ok] = await Promise.all([
      serverAnswers(savedServer()),
      first ? Promise.all([wait(LOGO_MS), Promise.race([ready, wait(PUSH_MS)])]) : undefined,
    ]);
    if (ok) {
      if (target.current) location.replace(target.current);
      else target.current = openServer(savedServer(), (await Promise.race([link?.(), wait(2000)])) || location.pathname);
      await wait(PAGE_MS); // this page is gone long before, unless the server's page doesn't open
    }
    busy.current = false;
    setView('failed');
  }, [ready, link]);

  useEffect(() => {
    go(true);
    const id = setTimeout(() => setView((v) => (v === 'logo' ? 'waiting' : v)), LOGO_MS + 1500);
    return () => clearTimeout(id);
  }, [go]);

  // Down for a moment, or back in signal: open without a tap
  useEffect(() => {
    if (view !== 'failed') return;
    const again = () => { go(false); };
    const id = setInterval(again, AGAIN_MS);
    window.addEventListener('online', again);
    return () => { clearInterval(id); window.removeEventListener('online', again); };
  }, [view, go]);

  if (view !== 'failed') {
    return (
      <div className="launch" role="status">
        <Logo width={200} className="animated" />
        <p className="launch-tag">{t(view === 'logo' ? 'tagline' : 'opening')}</p>
      </div>
    );
  }
  return (
    <div className="launch launch-failed">
      <Logo width={130} />
      <h1>{t('cant_open')}</h1>
      <p>{t('cant_open_help')}</p>
      <button type="button" className="btn primary block" onClick={() => { setView('waiting'); go(false); }}>{t('retry')}</button>
      {savedServer() !== DEFAULT_SERVER && <a className="link small" href={changeServerUrl()!}>{t('change_server')}</a>}
    </div>
  );
}
