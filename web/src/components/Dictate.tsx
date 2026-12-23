import { Loader2, Mic, Square } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { api } from '../api';
import { useI18n } from '../i18n';
import { isIosApp } from '../native';
import { mmss } from './Pace';

// Voice notes for the Vesume script: the candidate talks, the server turns it into text
// (speech to text in English or Arabic). If the server has no speech-to-text key, browsers
// that can recognise speech themselves (Chrome, Android) do it on the phone instead.
// The employer's job slides use it too (`url`), there with a round button (`compact`).
const MAX_S = 180;
// How long to wait for the microphone (including the permission question) before giving up
const MIC_WAIT_MS = 30_000;
const LOCALES: Record<string, string> = { ar: 'ar-EG', en: 'en-US', fr: 'fr-FR', de: 'de-DE', it: 'it-IT', es: 'es-ES' };

const pickMime = () => {
  if (typeof MediaRecorder === 'undefined') return '';
  return ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/aac'].find((m) => MediaRecorder.isTypeSupported(m)) || '';
};

const toBase64 = (blob: Blob) =>
  new Promise<string>((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(',')[1] || '');
    r.onerror = () => reject(r.error);
    r.readAsDataURL(blob);
  });

type Mode = 'server' | 'browser' | 'off';

export default function Dictate({ lang, onText, url = '/candidate/script/dictate', anyLanguage, compact, buttonText }: {
  lang: string; onText: (text: string) => void; url?: string;
  /** Let the server hear which language it is, instead of expecting `lang` */
  anyLanguage?: boolean;
  compact?: boolean; buttonText?: string;
}) {
  const { t } = useI18n();
  const [mode, setMode] = useState<Mode | null>(null);
  const [state, setState] = useState<'idle' | 'asking' | 'listening' | 'working'>('idle');
  const [secs, setSecs] = useState(0);
  const [level, setLevel] = useState(0);
  const [live, setLive] = useState('');
  const [error, setError] = useState('');
  const stop = useRef<() => void>(() => {});
  const cleanup = useRef<() => void>(() => {});

  useEffect(() => {
    // The iPhone app has no permission text for speech recognition, and iOS closes an app that tries without one
    const browserSR = !isIosApp() && ((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition);
    api<{ enabled: boolean }>(url)
      .then((r) => setMode(r.enabled && pickMime() ? 'server' : browserSR ? 'browser' : 'off'))
      .catch(() => setMode(browserSR ? 'browser' : 'off'));
    return () => cleanup.current();
  }, [url]);

  useEffect(() => {
    if (state !== 'listening') return;
    const started = Date.now();
    const id = window.setInterval(() => {
      const s = (Date.now() - started) / 1000;
      setSecs(s);
      if (s >= MAX_S) stop.current();
    }, 250);
    return () => window.clearInterval(id);
  }, [state]);

  if (!mode) return null;
  // No voice typing here: the phone's own keyboard has a microphone that works in every text box
  if (mode === 'off') return url.startsWith('/employer') && !compact ? <p className="muted small keyboard-mic"><Mic size={15} /> {t('keyboard_mic')}</p> : null;

  const startServer = async () => {
    let stream: MediaStream;
    try {
      // Never wait forever: some phones' in-app browsers neither ask nor answer
      setState('asking');
      let timedOut = false;
      let timer = 0;
      const ask = navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      // a microphone that arrives after we gave up is released again
      ask.then((s) => timedOut && s.getTracks().forEach((tr) => tr.stop())).catch(() => {});
      stream = await Promise.race([
        ask.finally(() => window.clearTimeout(timer)),
        new Promise<never>((_, reject) => {
          timer = window.setTimeout(() => {
            timedOut = true;
            reject(new Error('mic timeout'));
          }, MIC_WAIT_MS);
        }),
      ]);
    } catch {
      setState('idle');
      setError(t('dictate_no_mic'));
      return;
    }
    const mimeType = pickMime();
    const rec = new MediaRecorder(stream, mimeType ? { mimeType, audioBitsPerSecond: 48_000 } : undefined);
    const chunks: Blob[] = [];
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    // a small input meter, so people can see the phone hears them
    let raf = 0;
    let ctx: AudioContext | null = null;
    try {
      ctx = new AudioContext();
      const an = ctx.createAnalyser();
      an.fftSize = 256;
      ctx.createMediaStreamSource(stream).connect(an);
      const buf = new Uint8Array(an.frequencyBinCount);
      const tick = () => {
        an.getByteTimeDomainData(buf);
        let peak = 0;
        for (const v of buf) peak = Math.max(peak, Math.abs(v - 128));
        setLevel(Math.min(1, peak / 64));
        raf = requestAnimationFrame(tick);
      };
      tick();
    } catch {
      /* meter is optional */
    }
    cleanup.current = () => {
      cancelAnimationFrame(raf);
      ctx?.close().catch(() => {});
      stream.getTracks().forEach((tr) => tr.stop());
    };
    rec.onstop = async () => {
      cleanup.current();
      setState('working');
      try {
        const blob = new Blob(chunks, { type: rec.mimeType || mimeType || 'audio/webm' });
        const out = await api<{ text: string }>(url, {
          audio: await toBase64(blob), mime_type: blob.type, language_code: anyLanguage ? '' : lang,
        });
        onText(out.text);
      } catch (e: any) {
        setError(e.message);
      } finally {
        setState('idle');
      }
    };
    stop.current = () => rec.state !== 'inactive' && rec.stop();
    rec.start(1000);
    setSecs(0);
    setState('listening');
  };

  const startBrowser = () => {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    const sr = new SR();
    sr.lang = LOCALES[lang] || lang;
    sr.continuous = true;
    sr.interimResults = true;
    let finalText = '';
    // If the phone's speech recognition never starts (no question, no sound), stop and say so
    let started = false;
    sr.onstart = () => { started = true; };
    sr.onaudiostart = () => { started = true; };
    const watchdog = window.setTimeout(() => {
      if (started) return;
      try { sr.abort(); } catch { /* already stopped */ }
      setState('idle');
      setError(t('dictate_unavailable'));
    }, 8000);
    sr.onresult = (e: any) => {
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        if (e.results[i].isFinal) finalText += e.results[i][0].transcript + ' ';
        else interim += e.results[i][0].transcript;
      }
      setLive((finalText + interim).trim());
    };
    sr.onerror = (e: any) => {
      window.clearTimeout(watchdog);
      if (e.error === 'not-allowed' || e.error === 'service-not-allowed') setError(t('dictate_no_mic'));
      else if (e.error !== 'no-speech' && e.error !== 'aborted') setError(t('dictate_unavailable'));
    };
    sr.onend = () => {
      window.clearTimeout(watchdog);
      setState('idle');
      setLive('');
      if (finalText.trim()) onText(finalText.trim());
    };
    stop.current = () => sr.stop();
    cleanup.current = () => { window.clearTimeout(watchdog); sr.abort(); };
    try {
      sr.start();
    } catch {
      window.clearTimeout(watchdog);
      setError(t('dictate_unavailable'));
      return;
    }
    setSecs(0);
    setState('listening');
  };

  const start = () => {
    setError('');
    if (mode === 'server') startServer();
    else startBrowser();
  };

  return (
    <div className={'dictate ' + state + (compact ? ' compact' : '')}>
      {state === 'idle' && compact && (
        <button type="button" className="btn icon-only" onClick={start} aria-label={buttonText || t('dictate')} title={buttonText || t('dictate')}>
          <Mic size={19} />
        </button>
      )}
      {state === 'idle' && !compact && (
        <button type="button" className="btn dictate-btn block" onClick={start}>
          <Mic size={18} className="ico" /> {buttonText || t('dictate')}
        </button>
      )}
      {state === 'listening' && (
        <div className="dictate-live">
          <div className="dictate-head">
            <span className="rec-dot" /> <b>{t('dictate_listening')}</b>
            <span className="dictate-time" dir="ltr">{mmss(secs)} / {mmss(MAX_S)}</span>
          </div>
          {mode === 'server' ? (
            <div className="dictate-meter" aria-hidden>
              {Array.from({ length: 24 }, (_, i) => (
                <i key={i} style={{ height: `${12 + Math.max(0, level * 100 - Math.abs(12 - i) * 6)}%` }} />
              ))}
            </div>
          ) : (
            <p className="dictate-text" dir="auto">{live || '…'}</p>
          )}
          <button type="button" className="btn primary block" onClick={() => stop.current()}>
            <Square size={15} className="ico" /> {t('dictate_stop')}
          </button>
        </div>
      )}
      {state === 'asking' && (
        <div className="dictate-live center"><Loader2 size={18} className="ico spin" /> {t('dictate_asking')}</div>
      )}
      {state === 'working' && (
        <div className="dictate-live center"><Loader2 size={18} className="ico spin" /> {t('dictate_working')}</div>
      )}
      {state === 'idle' && !error && !buttonText && !compact && <p className="muted small">{t('dictate_help')}</p>}
      {error && <p className="error small">{error}</p>}
    </div>
  );
}
