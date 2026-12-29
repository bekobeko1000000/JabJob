import { useEffect, useState } from 'react';
import { Logo } from './Logo';
import { tr } from '../i18n';

const DURATION = 1900; // ms until the app continues; the fade-out takes the last 300 ms

/** The logo builds itself, then the app opens. (The installed app's start: Opening.tsx.) */
export default function LaunchSplash({ onDone }: { onDone: () => void }) {
  const [leaving, setLeaving] = useState(false);
  useEffect(() => {
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    const total = reduced ? 600 : DURATION;
    const a = setTimeout(() => setLeaving(true), total - 300);
    const b = setTimeout(onDone, total);
    return () => { clearTimeout(a); clearTimeout(b); };
  }, [onDone]);
  return (
    <div className={'launch' + (leaving ? ' leaving' : '')} aria-hidden="true">
      <Logo width={200} className="animated" />
      <p className="launch-tag">{tr('tagline')}</p>
    </div>
  );
}
