import { useState } from 'react';
import { useI18n } from '../i18n';

// Teleprompter reading pace in words per minute (70 to 180), saved on this device and
// shared by the script screen and the camera.
export const WPM_MIN = 70;
export const WPM_MAX = 180;
const KEY = 'jj-wpm';

export function usePace() {
  const [wpm, setWpmState] = useState(() => Math.min(WPM_MAX, Math.max(WPM_MIN, +(localStorage.getItem(KEY) || 130))));
  const setWpm = (w: number) => {
    setWpmState(w);
    localStorage.setItem(KEY, String(w));
  };
  return [wpm, setWpm] as const;
}

export const countWords = (s: string) => s.trim().split(/\s+/).filter(Boolean).length;
export const readSeconds = (words: number, wpm: number) => (words ? Math.round((words / wpm) * 60) : 0);
export const mmss = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

export function PaceGauge({ wpm, onChange, seconds, className = '' }: { wpm: number; onChange: (w: number) => void; seconds?: number; className?: string }) {
  const { t } = useI18n();
  return (
    <label className={'pace ' + className}>
      <span className="pace-head"><span>{t('pace')}</span><b>{wpm} <small>{t('wpm')}</small></b></span>
      <input type="range" min={WPM_MIN} max={WPM_MAX} step={5} value={wpm} onChange={(e) => onChange(+e.target.value)} aria-label={t('pace')} />
      <span className="pace-scale" dir="ltr"><span>{WPM_MIN}</span><span>125</span><span>{WPM_MAX}</span></span>
      {!!seconds && <span className="pace-time">{t('read_time').replace('{t}', mmss(seconds))}</span>}
    </label>
  );
}

/** Script length against the Vesume limits: a bar with the minimum mark, and advice. */
export function ScriptFit({ words, wpm, min, max }: { words: number; wpm: number; min: number; max: number }) {
  const { t } = useI18n();
  const secs = readSeconds(words, wpm);
  const fitWords = Math.floor((max * wpm) / 60);
  const minWords = Math.ceil((min * wpm) / 60);
  const state = !words ? 'empty' : secs > max ? 'long' : secs < min ? 'short' : 'ok';
  return (
    <div className={'script-fit ' + state}>
      <div className="fit-bar">
        <i style={{ width: `${Math.min(100, (secs / max) * 100)}%` }} />
        <span className="fit-min" style={{ insetInlineStart: `${(min / max) * 100}%` }} />
      </div>
      <div className="fit-text">
        <b>{mmss(secs)}</b> / {mmss(max)} · {words} {t('words')}
        {state === 'long' && <span> · {t('script_too_long').replace('{n}', String(words - fitWords))}</span>}
        {state === 'short' && <span> · {t('script_short').replace('{n}', String(minWords - words))}</span>}
        {state === 'ok' && <span> · {t('script_fits')}</span>}
      </div>
    </div>
  );
}
