import { useCallback, useEffect, useRef, useState } from 'react';
import { useI18n } from '../i18n';
import { track } from '../api';

// Camera recorder used for both modes:
//  - "vesume": the candidate's own script scrolls over the camera like a
//    teleprompter, with speed and text-size controls. 30 to 60 seconds.
//  - "reply": the employer's question stays on screen. Up to 90 seconds.
// Unlimited retakes; nothing leaves the device until "Use this take".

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
  minSeconds = 0,
  maxSeconds,
  onAccept,
}: {
  mode: 'vesume' | 'reply';
  script?: string;
  question?: string;
  minSeconds?: number;
  maxSeconds: number;
  onAccept: (take: Take, takeCount: number) => void;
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

  const [phase, setPhase] = useState<'idle' | 'countdown' | 'recording' | 'review'>('idle');
  const [count, setCount] = useState(3);
  const [elapsed, setElapsed] = useState(0);
  const [take, setTake] = useState<Take | null>(null);
  const [takes, setTakes] = useState(0);
  const [error, setError] = useState('');
  const [speed, setSpeed] = useState(28); // px per second
  const [fontSize, setFontSize] = useState(26);

  // open camera
  useEffect(() => {
    let cancelled = false;
    navigator.mediaDevices
      ?.getUserMedia({ video: { facingMode: 'user', width: { ideal: 720 }, height: { ideal: 1280 } }, audio: true })
      .then((stream) => {
        if (cancelled) return stream.getTracks().forEach((tr) => tr.stop());
        streamRef.current = stream;
        if (liveRef.current) liveRef.current.srcObject = stream;
      })
      .catch(() => setError(t('camera_error')));
    if (!navigator.mediaDevices) setError(t('camera_error'));
    return () => {
      cancelled = true;
      streamRef.current?.getTracks().forEach((tr) => tr.stop());
      cancelAnimationFrame(rafRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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
    track('vesume_record_start');
    setPhase('countdown');
    setCount(3);
    let n = 3;
    const timer = setInterval(() => {
      n -= 1;
      setCount(n);
      if (n <= 0) {
        clearInterval(timer);
        begin();
      }
    }, 1000);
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

  const tooShort = take ? take.duration < minSeconds : false;
  const remaining = Math.max(0, maxSeconds - elapsed);

  return (
    <div className="recorder">
      <div className="stage">
        {phase === 'review' && take ? (
          <video className="preview" src={take.url} controls playsInline autoPlay />
        ) : (
          <video ref={liveRef} className="live mirror" autoPlay muted playsInline />
        )}

        {phase !== 'review' && mode === 'vesume' && script && (
          <div className="teleprompter" style={{ fontSize }}>
            <div ref={promptRef} className="prompt-text">
              {script}
            </div>
          </div>
        )}
        {phase !== 'review' && mode === 'reply' && question && (
          <div className="question-overlay">
            <div className="q-label">{t('question')}</div>
            {question}
          </div>
        )}

        {phase === 'countdown' && <div className="countdown">{count}</div>}
        {phase === 'recording' && (
          <div className={'timer' + (elapsed < minSeconds ? ' warn' : '')}>
            <span className="rec-dot" /> {Math.floor(elapsed)}s / {maxSeconds}s
            {remaining <= 10 && <span> · {Math.ceil(remaining)}</span>}
          </div>
        )}
        {error && <div className="cam-error">{error}</div>}
      </div>

      <div className="rec-controls">
        {phase === 'idle' && (
          <>
            {mode === 'vesume' && script && (
              <div className="prompt-settings">
                <label>
                  {t('speed')}
                  <input type="range" min={10} max={80} value={speed} onChange={(e) => setSpeed(+e.target.value)} />
                </label>
                <label>
                  {t('text_size')}
                  <input type="range" min={18} max={44} value={fontSize} onChange={(e) => setFontSize(+e.target.value)} />
                </label>
              </div>
            )}
            <button className="btn primary big" disabled={!!error && !streamRef.current} onClick={startCountdown}>
              ● {t('start_recording')}
            </button>
            {mode === 'vesume' && (
              <label className="btn ghost">
                {t('upload_gallery')}
                <input
                  type="file"
                  accept="video/*"
                  hidden
                  onChange={(e) => e.target.files?.[0] && fromGallery(e.target.files[0])}
                />
              </label>
            )}
          </>
        )}
        {phase === 'recording' && (
          <button className="btn danger big" onClick={stop}>
            ■ {t('stop')}
          </button>
        )}
        {phase === 'review' && take && (
          <>
            <div className="muted small">
              {Math.round(take.duration)}s · take {takes}
              {tooShort && <span className="warn-text"> · aim for at least {minSeconds}s</span>}
            </div>
            <div className="row">
              <button className="btn ghost" onClick={retake}>
                ↺ {t('retake')}
              </button>
              <button className="btn primary" onClick={() => onAccept(take, takes)}>
                ✓ {t('use_take')}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
