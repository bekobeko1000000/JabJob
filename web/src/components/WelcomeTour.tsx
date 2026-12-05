import { useRef, useState } from 'react';
import { BellRing, CalendarCheck, Hand, Video } from 'lucide-react';
import { useI18n, type Key } from '../i18n';
import { haptic } from '../theme';
import { LogoMark } from './Logo';

const KEY = 'jj-tour-done';
export const tourDone = () => localStorage.getItem(KEY) === '1';

const SLIDES: { icon: typeof Video; title: Key; text: Key; tone: string; extra?: typeof Video }[] = [
  { icon: Video, title: 'tour1_title', text: 'tour1_text', tone: 'brand' },
  { icon: Hand, title: 'tour2_title', text: 'tour2_text', tone: 'violet' },
  { icon: CalendarCheck, title: 'tour3_title', text: 'tour3_text', tone: 'good', extra: BellRing },
];

/** Three swipeable screens shown the first time JabJob opens on a device. */
export default function WelcomeTour({ onDone }: { onDone: () => void }) {
  const { t, lang } = useI18n();
  const [i, setI] = useState(0);
  const x0 = useRef<number | null>(null);
  const finish = () => {
    localStorage.setItem(KEY, '1');
    onDone();
  };
  const go = (n: number) => {
    haptic(8);
    if (n >= SLIDES.length) return finish();
    setI(Math.max(0, n));
  };
  const rtl = lang === 'ar';
  const s = SLIDES[i];
  return (
    <div
      className="tour"
      onTouchStart={(e) => (x0.current = e.touches[0].clientX)}
      onTouchEnd={(e) => {
        if (x0.current === null) return;
        const dx = e.changedTouches[0].clientX - x0.current;
        x0.current = null;
        if (Math.abs(dx) < 50) return;
        go(i + ((dx < 0) !== rtl ? 1 : -1));
      }}
    >
      <div className="tour-top">
        <LogoMark size={34} />
        <button className="link muted" onClick={finish}>{t('skip')}</button>
      </div>
      <div className="tour-slide" key={i}>
        <div className={'tour-art ' + s.tone}>
          <div className="tour-orb" />
          <s.icon size={84} strokeWidth={1.6} />
          {s.extra && <s.extra size={36} className="tour-extra" />}
        </div>
        <h1>{t(s.title)}</h1>
        <p className="lead">{t(s.text)}</p>
      </div>
      <div className="tour-bottom">
        <div className="dots">
          {SLIDES.map((_, n) => <button key={n} className={n === i ? 'on' : ''} onClick={() => go(n)} aria-label={`${n + 1}`} />)}
        </div>
        <button className="btn primary big block" onClick={() => go(i + 1)}>
          {i === SLIDES.length - 1 ? t('get_started') : t('next')}
        </button>
      </div>
    </div>
  );
}
