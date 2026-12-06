import { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { RefreshCcw, Upload, X } from 'lucide-react';
import { useI18n } from '../i18n';
import { track } from '../api';

// Camera recorder used for both modes:
//  - "vesume": the candidate's own script scrolls over the camera like a
//    teleprompter, with speed and text-size controls. 30 to 60 seconds.
//  - "reply": the employer's question stays on screen. Up to 90 seconds.
// Unlimited retakes; nothing leaves the device until "Use this take".
// Studio theme: the recorder fills the whole screen like a phone camera app.

export interface Take {
  blob: Blob;
  url: string;
  duration: number;
  mimeType: string;
}

function pickMimeType(): string {
  const candidates = [
    'video/webm;codecs=vp9,opus',
    'video/webm;codecs=vp8,opus',
    'video/webm',
    'video/mp4;codecs=avc1,mp4a',
    'video/mp4',
  ];
  if (typeof MediaRecorder === 'undefined') return '';
  return candidates.find((c) => MediaRecorder.isTypeSupported(c)) || '';
}

export default function Recorder({
  mode,
  script,
  question,
  label,
  minSeconds = 0,
  maxSeconds,
  thinkSeconds = 15,
  onAccept,
  onClose,
}: {
  mode: 'vesume' | 'reply';
  script?: string;
  question?: string;
  /** Small line above the question, e.g. "Question 1 of 3 · Four Seasons" */
  label?: string;
  minSeconds?: number;
  maxSeconds: number;
  /** Reply mode: seconds to think before recording starts by itself */
  thinkSeconds?: number;
  onAccept: (take: Take, takeCount: number) => void;
  onClose?: () => void;
}) {
  const { t } = useI18n();
  const liveRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const recRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const startRef = useRef(0);
  const promptRef = useRef<HTMLDivElement>(null);
  const scrollRef = useRef(0);
  const rafRef = useRef(0);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const thinkRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const [phase, setPhase] = useState<'idle' | 'think' | 'countdown' | 'recording' | 'review'>(mode === 'reply' ? 'think' : 'idle');
  const [count, setCount] = useState(3);
  const [think, setThink] = useState(thinkSeconds);
  const [elapsed, setElapsed] = useState(0);
  const [take, setTake] = useState<Take | null>(null);
  const [takes, setTakes] = useState(0);
  const [error, setError] = useState('');
  const [ready, setReady] = useState(false);
  const [facing, setFacing] = useState<'user' | 'environment'>('user');
  const [speed, setSpeed] = useState(28); // px per second
  const [fontSize, setFontSize] = useState(30);

  // The camera fills the screen: stop the page behind it from scrolling.
  useEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = prev;
    };
  }, []);

  // open (or switch) the camera
  useEffect(() => {
    let cancelled = false;
    setReady(false);
    streamRef.current?.getTracks().forEach((x) => x.stop());
    if (!navigator.mediaDevices) {
      setError(t('camera_error'));
      return;
    }
    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: facing, width: { ideal: 720 }, height: { ideal: 1280 } }, audio: true })
      .then((stream) => {
        if (cancelled) return stream.getTracks().forEach((x) => x.stop());
        streamRef.current = stream;
        if (liveRef.current) liveRef.current.srcObject = stream;
        setError('');
        setReady(true);
      })
      .catch(() => setError(t('camera_error')));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [facing]);

  useEffect(
    () => () => {
      streamRef.current?.getTracks().forEach((x) => x.stop());
      cancelAnimationFrame(rafRef.current);
      if (timerRef.current) clearInterval(timerRef.current);
      if (thinkRef.current) clearInterval(thinkRef.current);
    },
    [],
  );

  // keep the live preview attached when returning from review
  useEffect(() => {
    if (phase !== 'review' && liveRef.current && streamRef.current) liveRef.current.srcObject = streamRef.current;
  }, [phase]);

  const scrollPrompt = useCallback(() => {
    let last = performance.now();
    const step = (now: number) => {
      const dt = (now - last) / 1000;
      last = now;
      scrollRef.current += speed * dt;
      if (promptRef.current) promptRef.current.style.transform = `translateY(${-scrollRef.current}px)`;
      setElapsed((now - startRef.current) / 1000);
      rafRef.current = requestAnimationFrame(step);
    };
    rafRef.current = requestAnimationFrame(step);
  }, [speed]);

  const stop = useCallback(() => {
    cancelAnimationFrame(rafRef.current);
    if (recRef.current && recRef.current.state !== 'inactive') recRef.current.stop();
  }, []);

  // auto-stop at the limit
  useEffect(() => {
    if (phase === 'recording' && elapsed >= maxSeconds) stop();
  }, [elapsed, maxSeconds, phase, stop]);

  const begin = () => {
    const stream = streamRef.current;
    if (!stream) return;
    const mimeType = pickMimeType();
    const rec = new MediaRecorder(stream, mimeType ? { mimeType, videoBitsPerSecond: 1_500_000 } : undefined);
    chunksRef.current = [];
    rec.ondataavailable = (e) => e.data.size && chunksRef.current.push(e.data);
    rec.onstop = () => {
      const duration = (performance.now() - startRef.current) / 1000;
      const type = (rec.mimeType || mimeType || 'video/webm').split(';')[0];
      const blob = new Blob(chunksRef.current, { type });
      setTake({ blob, url: URL.createObjectURL(blob), duration, mimeType: type });
      setTakes((n) => n + 1);
      setPhase('review');
    };
    recRef.current = rec;
    scrollRef.current = 0;
    if (promptRef.current) promptRef.current.style.transform = 'translateY(0)';
    rec.start(1000);
    startRef.current = performance.now();
    setElapsed(0);
    setPhase('recording');
    scrollPrompt();
  };

  const startCountdown = () => {
    if (thinkRef.current) clearInterval(thinkRef.current);
    if (timerRef.current) clearInterval(timerRef.current);
    track(mode === 'vesume' ? 'vesume_record_start' : 'reply_record_start');
    setPhase('countdown');
    setCount(3);
    let n = 3;
    timerRef.current = setInterval(() => {
      n -= 1;
      setCount(n);
      if (n <= 0) {
        if (timerRef.current) clearInterval(timerRef.current);
        begin();
      }
    }, 1000);
  };

  // Reply mode: a short think time, then recording starts by itself
  useEffect(() => {
    if (phase !== 'think' || !ready) return;
    setThink(thinkSeconds);
    let n = thinkSeconds;
    thinkRef.current = setInterval(() => {
      n -= 1;
      setThink(n);
      if (n <= 0) startCountdown();
    }, 1000);
    return () => {
      if (thinkRef.current) clearInterval(thinkRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase, ready]);

  const shutter = () => {
    if (phase === 'recording') stop();
    else if (phase === 'idle' || phase === 'think') startCountdown();
  };

  const retake = () => {
    if (take) URL.revokeObjectURL(take.url);
    setTake(null);
    setElapsed(0);
    scrollRef.current = 0;
    if (promptRef.current) promptRef.current.style.transform = 'translateY(0)';
    setPhase('idle');
  };

  const fromGallery = (file: File) => {
    const url = URL.createObjectURL(file);
    const probe = document.createElement('video');
    probe.preload = 'metadata';
    probe.onloadedmetadata = () => {
      setTake({ blob: file, url, duration: probe.duration || 0, mimeType: file.type || 'video/mp4' });
      setTakes((n) => n + 1);
      setPhase('review');
    };
    probe.src = url;
  };

  const close = () => {
    stop();
    if (onClose) onClose();
    else history.back();
  };

  const tooShort = take ? take.duration < minSeconds : false;
  const remaining = Math.max(0, maxSeconds - elapsed);
  const mmss = (s: number) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  const live = phase !== 'review';
  const r = 38;
  const circ = 2 * Math.PI * r;

  // Drawn straight into <body> so it covers the top bar and tabs on every page.
  return createPortal(
    <div className="camfull recorder" role="dialog" aria-modal="true" dir={document.documentElement.dir}>
      {phase === 'review' && take ? (
        <video className="cam-video preview" src={take.url} controls playsInline autoPlay />
      ) : (
        <video ref={liveRef} className={'cam-video live' + (facing === 'user' ? ' mirror' : '')} autoPlay muted playsInline />
      )}
      {live && <div className="cam-shade" />}
      {live && phase !== 'recording' && <div className="cam-grid" />}

      <div className="cam-top">
        <button className="cam-btn" onClick={close} aria-label={t('close')}><X size={22} /></button>
        {live && (
          <span className={'cam-pill' + (phase === 'recording' && elapsed < minSeconds ? ' warn' : '')}>
            {phase === 'recording' && <span className="rec-dot" />}
            <b>{mmss(phase === 'recording' ? elapsed : 0)}</b>
            <span className="of">/ {mmss(maxSeconds)}</span>
          </span>
        )}
        {phase === 'review' && take && <span className="cam-pill">{t('take_n').replace('{n}', String(takes))} · {Math.round(take.duration)}s</span>}
        <span style={{ width: 48 }} />
      </div>

      {live && mode === 'vesume' && script && (
        <div className="cam-prompt">
          <div ref={promptRef} className="prompt-text" style={{ fontSize }}>{script}</div>
        </div>
      )}
      {live && mode === 'vesume' && script && phase === 'idle' && (
        <div className="cam-tune">
          <label>{t('speed')}<input type="range" min={10} max={80} value={speed} onChange={(e) => setSpeed(+e.target.value)} /></label>
          <label>{t('text_size')}<input type="range" min={20} max={46} value={fontSize} onChange={(e) => setFontSize(+e.target.value)} /></label>
        </div>
      )}
      {live && mode === 'reply' && question && (
        <div className="cam-question">
          <div className="q-label">{label || t('question')}</div>
          <p>{question}</p>
        </div>
      )}
      {phase === 'think' && ready && (
        <div className="cam-side">
          <div className="think-ring" title={t('think_help')}>
            <svg viewBox="0 0 84 84"><circle cx="42" cy="42" r={r} fill="none" stroke="rgba(255,255,255,.25)" strokeWidth="4" />
              <circle cx="42" cy="42" r={r} fill="none" stroke="#fff" strokeWidth="4" strokeLinecap="round" strokeDasharray={circ} strokeDashoffset={circ * (1 - think / thinkSeconds)} style={{ transition: 'stroke-dashoffset 1s linear' }} /></svg>
            <b>{String(Math.max(0, think)).padStart(2, '0')}</b>
            <small>{t('think')}</small>
          </div>
        </div>
      )}

      {phase === 'countdown' && <div className="cam-count">{count}</div>}
      {error && <div className="cam-error">{error}</div>}

      {phase === 'recording' && (
        <div className="cam-progress">
          <i style={{ width: `${Math.min(100, (elapsed / maxSeconds) * 100)}%` }} />
          {minSeconds > 0 && <span className="min" style={{ insetInlineStart: `${(minSeconds / maxSeconds) * 100}%` }} />}
          {remaining <= 10 && <span className="sr-only">{Math.ceil(remaining)}</span>}
        </div>
      )}

      {live ? (
        <div className="cam-bottom">
          {mode === 'vesume' && phase === 'idle' ? (
            <label className="cam-btn" aria-label={t('upload_gallery')} title={t('upload_gallery')}>
              <Upload size={21} />
              <input type="file" accept="video/*" onChange={(e) => e.target.files?.[0] && fromGallery(e.target.files[0])} />
            </label>
          ) : (
            <span style={{ width: 48 }} />
          )}
          <button
            className={'shutter' + (phase === 'recording' ? ' on' : '')}
            onClick={shutter}
            disabled={phase === 'countdown' || !ready}
            aria-label={phase === 'recording' ? t('stop') : t('start_recording')}
          >
            <i />
          </button>
          <button className="cam-btn" onClick={() => setFacing((f) => (f === 'user' ? 'environment' : 'user'))}
            disabled={phase === 'recording' || phase === 'countdown'} aria-label={t('flip_camera')}>
            <RefreshCcw size={21} />
          </button>
        </div>
      ) : (
        take && (
          <div className="cam-review-actions">
            {tooShort && <div className="note"><span className="warn-text">{t('aim_min').replace('{n}', String(minSeconds))}</span></div>}
            <div className="row">
              <button className="btn ghost" onClick={retake}>{t('retake')}</button>
              <button className="btn lime" onClick={() => onAccept(take, takes)}>{t('use_take')}</button>
            </div>
          </div>
        )
      )}
    </div>,
    document.body,
  );
}
