import { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Camera, Play, RefreshCcw, Settings, Upload, X } from 'lucide-react';
import SideTag from './SideTag';
import StepBar from './StepBar';
import { useI18n } from '../i18n';
import { PaceGauge, countWords, readSeconds as readSecs, usePace } from './Pace';
import { ApiError, track } from '../api';
import { askUpright, CameraError, cameraMessage, cameraSettingsUrl, openCamera, phoneCameraWorks, runningIn, type CameraProblem } from '../camera';
import { videoMimeType } from '../recording';

// Camera recorder used for both modes:
//  - "vesume": the candidate's own script scrolls over the camera like a
//    teleprompter, with a words-per-minute pace gauge and text size. 30 to 60 seconds.
//  - "reply": the employer's question stays on screen. Up to 90 seconds.
/** No answer from the camera after this long: say something instead of a black screen */
const SLOW_MS = 10_000;

// Unlimited retakes; nothing leaves the device until "Use this take".
// Studio theme: the recorder fills the whole screen like a phone camera app.

export interface Take {
  blob: Blob;
  url: string;
  duration: number;
  mimeType: string;
}

/** The finished take, filling the screen. It has its own play button: the player's usual controls
 *  sit at the bottom, underneath "Retake" and "Use this take". */
function TakePreview({ url }: { url: string }) {
  const { t } = useI18n();
  const ref = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  const [failed, setFailed] = useState(false);
  const toggle = () => {
    const v = ref.current;
    if (!v) return;
    if (v.paused) v.play().catch(() => {});
    else v.pause();
  };
  return (
    <>
      <video ref={ref} className="cam-video preview" src={url} playsInline autoPlay
        onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)}
        onError={() => setFailed(true)} />
      {failed ? (
        <div className="cam-error" role="alert"><p>{t('take_cant_play')}</p></div>
      ) : (
        <button type="button" className="tap-play" aria-label={t(playing ? 'pause' : 'play')} onClick={toggle}>
          {!playing && <span className="tap-play-icon"><Play size={30} fill="currentColor" /></span>}
        </button>
      )}
    </>
  );
}

export default function Recorder({
  mode,
  script,
  question,
  label,
  job,
  minSeconds = 0,
  maxSeconds,
  thinkSeconds = 15,
  step,
  progress = 0,
  onAccept,
  onClose,
}: {
  mode: 'vesume' | 'reply';
  script?: string;
  question?: string;
  /** Small line above the question, e.g. "Question 1 of 3 · Four Seasons" */
  label?: string;
  /** The job they are recording for, kept in view on every step */
  job?: string;
  minSeconds?: number;
  maxSeconds: number;
  /** Reply mode: seconds to think before recording starts by itself */
  thinkSeconds?: number;
  /** Guided flow: which step this recording is. Shows the step bar, and "Next" (or a swipe) goes on */
  step?: { n: number; total: number };
  /** Upload progress (percent) while `onAccept` is working */
  progress?: number;
  /** May return a promise: the take stays on screen until it settles, and a failure is shown with a way to try again */
  onAccept: (take: Take, takeCount: number) => void | Promise<void>;
  onClose?: () => void;
}) {
  const { t } = useI18n();
  const liveRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const turnedRef = useRef<MediaStream | null>(null); // the stream we already asked to stand upright
  const recRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const accRef = useRef(0); // seconds recorded in earlier segments (before a pause)
  const segRef = useRef(0); // start of the running segment, 0 while paused
  const userStopRef = useRef(false);
  const pxRef = useRef(28); // teleprompter scroll, px per second (from the wpm gauge)
  const wakeRef = useRef<{ release: () => Promise<void> } | null>(null);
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
  const [camera, setCamera] = useState<{ problem: CameraProblem; code: string } | null>(null);
  const [ready, setReady] = useState(false);
  const [facing, setFacing] = useState<'user' | 'environment'>('user');
  const [wpm, setPace] = usePace();
  const [hitLimit, setHitLimit] = useState(false);
  const [paused, setPaused] = useState(false);
  const [interrupted, setInterrupted] = useState(false);
  const [camKey, setCamKey] = useState(0);
  const [fontSize, setFontSize] = useState(30);
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState('');
  const touch = useRef<{ x: number; y: number } | null>(null);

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
    const slow = setTimeout(() => setCamera({ problem: 'slow', code: '' }), SLOW_MS);
    openCamera(facing)
      .then((stream) => {
        if (cancelled) return stream.getTracks().forEach((x) => x.stop());
        streamRef.current = stream;
        if (liveRef.current) liveRef.current.srcObject = stream;
        setCamera(null);
        setReady(true);
      })
      .catch((e) => {
        if (cancelled) return;
        const problem = e instanceof CameraError ? e.problem : 'other';
        setCamera({ problem, code: e.message });
        track('camera_error', { source: `${runningIn()}:${e.message}` });
      })
      .finally(() => clearTimeout(slow));
    return () => {
      cancelled = true;
      clearTimeout(slow);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [facing, camKey]);

  // A wide picture on a phone held upright: ask once for a tall one (never while recording).
  // The size comes from the picture itself: phones disagree on what the camera's settings mean.
  const checkShape = () => {
    const v = liveRef.current;
    const stream = streamRef.current;
    if (!v || !stream || turnedRef.current === stream || recRef.current?.state === 'recording') return;
    if (v.videoWidth <= v.videoHeight || !matchMedia('(orientation: portrait) and (pointer: coarse)').matches) return;
    turnedRef.current = stream;
    askUpright(stream).catch(() => {});
  };

  // Back from Settings, a call or another app: try the camera again without being asked
  const failed = !!camera && camera.problem !== 'slow';
  useEffect(() => {
    if (!failed) return;
    const onVis = () => { if (document.visibilityState === 'visible') setCamKey((k) => k + 1); };
    document.addEventListener('visibilitychange', onVis);
    return () => document.removeEventListener('visibilitychange', onVis);
  }, [failed]);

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

  const recordedNow = () => accRef.current + (segRef.current ? (performance.now() - segRef.current) / 1000 : 0);

  const scrollPrompt = useCallback(() => {
    let last = performance.now();
    const step = (now: number) => {
      const dt = Math.min(0.25, (now - last) / 1000);
      last = now;
      if (segRef.current) {
        scrollRef.current += pxRef.current * dt;
        if (promptRef.current) promptRef.current.style.transform = `translateY(${-scrollRef.current}px)`;
      }
      setElapsed(recordedNow());
      rafRef.current = requestAnimationFrame(step);
    };
    rafRef.current = requestAnimationFrame(step);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const stop = useCallback(() => {
    userStopRef.current = true;
    cancelAnimationFrame(rafRef.current);
    if (recRef.current && recRef.current.state !== 'inactive') recRef.current.stop();
  }, []);

  // auto-stop at the limit
  useEffect(() => {
    if (phase === 'recording' && elapsed >= maxSeconds) {
      setHitLimit(true);
      stop();
    }
  }, [elapsed, maxSeconds, phase, stop]);

  // ---- Interruptions (a notification, a call, the phone locking) ----
  // The recording pauses instead of ending, and carries on by itself when the camera
  // and microphone come back. If the phone ends the recording anyway, the part already
  // recorded is kept and shown for review.
  const tracksLive = () => !!streamRef.current && streamRef.current.getTracks().every((x) => x.readyState === 'live');
  const pauseRec = useCallback(() => {
    const rec = recRef.current;
    if (!rec || rec.state === 'inactive' || !segRef.current) return;
    accRef.current = recordedNow();
    segRef.current = 0;
    try {
      if (rec.state === 'recording') rec.pause();
    } catch {
      /* the phone may already have paused it */
    }
    setPaused(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const resumeRec = useCallback(() => {
    const rec = recRef.current;
    if (!rec || rec.state === 'inactive' || segRef.current || document.visibilityState !== 'visible') return;
    if (!tracksLive()) {
      // The camera or microphone was taken away for good: keep what we have.
      setInterrupted(true);
      cancelAnimationFrame(rafRef.current);
      rec.stop();
      return;
    }
    try {
      if (rec.state === 'paused') rec.resume();
    } catch {
      /* ignore */
    }
    segRef.current = performance.now();
    setPaused(false);
  }, []);

  useEffect(() => {
    if (phase !== 'recording') return;
    const onVis = () => {
      if (document.visibilityState === 'hidden') pauseRec();
      else setTimeout(resumeRec, 400);
    };
    const tracks = streamRef.current?.getTracks() || [];
    const onMute = () => pauseRec();
    const onUnmute = () => setTimeout(resumeRec, 300);
    const onEnded = () => {
      setInterrupted(true);
      const rec = recRef.current;
      cancelAnimationFrame(rafRef.current);
      if (rec && rec.state !== 'inactive') rec.stop();
    };
    document.addEventListener('visibilitychange', onVis);
    window.addEventListener('pagehide', pauseRec);
    tracks.forEach((x) => {
      x.addEventListener('mute', onMute);
      x.addEventListener('unmute', onUnmute);
      x.addEventListener('ended', onEnded);
    });
    // Keep the screen on while recording
    (navigator as any).wakeLock?.request('screen').then((l: any) => (wakeRef.current = l)).catch(() => {});
    return () => {
      document.removeEventListener('visibilitychange', onVis);
      window.removeEventListener('pagehide', pauseRec);
      tracks.forEach((x) => {
        x.removeEventListener('mute', onMute);
        x.removeEventListener('unmute', onUnmute);
        x.removeEventListener('ended', onEnded);
      });
      wakeRef.current?.release().catch(() => {});
      wakeRef.current = null;
    };
  }, [phase, pauseRec, resumeRec]);

  // Teleprompter pace: words per minute -> pixels per second for this script and text size
  const readSeconds = readSecs(countWords(script || ''), wpm);
  const measurePace = () => {
    const el = promptRef.current;
    const box = el?.parentElement;
    if (!el || !box || !readSeconds) return;
    // Scroll the whole text past the top third of the box in the reading time
    const distance = Math.max(0, el.scrollHeight - box.clientHeight * 0.35);
    pxRef.current = Math.max(4, distance / readSeconds);
  };

  const begin = () => {
    const stream = streamRef.current;
    if (!stream) return;
    const mimeType = videoMimeType();
    const rec = new MediaRecorder(stream, mimeType ? { mimeType, videoBitsPerSecond: 1_500_000 } : undefined);
    chunksRef.current = [];
    userStopRef.current = false;
    rec.ondataavailable = (e) => e.data.size && chunksRef.current.push(e.data);
    // The phone itself paused or resumed the recorder (Safari does this on interruptions)
    rec.onpause = () => {
      if (segRef.current) {
        accRef.current = recordedNow();
        segRef.current = 0;
        setPaused(true);
      }
    };
    rec.onresume = () => {
      if (!segRef.current) {
        segRef.current = performance.now();
        setPaused(false);
      }
    };
    rec.onerror = () => setInterrupted(true);
    rec.onstop = () => {
      cancelAnimationFrame(rafRef.current);
      const duration = recordedNow();
      segRef.current = 0;
      if (!userStopRef.current) setInterrupted(true);
      setPaused(false);
      const type = (rec.mimeType || mimeType || 'video/webm').split(';')[0];
      const blob = new Blob(chunksRef.current, { type });
      setTake({ blob, url: URL.createObjectURL(blob), duration, mimeType: type });
      setTakes((n) => n + 1);
      setPhase('review');
    };
    recRef.current = rec;
    scrollRef.current = 0;
    if (promptRef.current) promptRef.current.style.transform = 'translateY(0)';
    measurePace();
    // Small chunks: if the phone kills the recording, little is lost
    rec.start(500);
    accRef.current = 0;
    segRef.current = performance.now();
    setElapsed(0);
    setPaused(false);
    setInterrupted(false);
    setHitLimit(false);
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
    if (phase === 'recording' && paused) resumeRec();
    else if (phase === 'recording') stop();
    else if (phase === 'idle' || phase === 'think') startCountdown();
  };

  const retake = () => {
    if (take) URL.revokeObjectURL(take.url);
    setTake(null);
    setElapsed(0);
    setInterrupted(false);
    setSendError('');
    // The phone may have taken the camera away during an interruption: open it again
    if (!tracksLive()) setCamKey((k) => k + 1);
    scrollRef.current = 0;
    if (promptRef.current) promptRef.current.style.transform = 'translateY(0)';
    setPhase('idle');
  };

  const fromGallery = (file: File) => {
    setError('');
    const url = URL.createObjectURL(file);
    const probe = document.createElement('video');
    probe.preload = 'metadata';
    probe.onloadedmetadata = () => {
      setTake({ blob: file, url, duration: probe.duration || 0, mimeType: file.type || 'video/mp4' });
      setTakes((n) => n + 1);
      setSendError('');
      setPhase('review');
    };
    probe.onerror = () => setError(t('video_unreadable'));
    probe.src = url;
  };

  const accept = async () => {
    if (!take || sending) return;
    setSending(true);
    setSendError('');
    try {
      await onAccept(take, takes); // the parent moves on; this recorder closes
    } catch (e: any) {
      setSendError(e instanceof ApiError ? e.message : t('try_again'));
      setSending(false);
    }
  };

  // Guided flow: swiping the finished take forward is the same as "Next"
  const onTouchStart = (e: React.TouchEvent) => {
    const p = e.touches[0];
    touch.current = step && phase === 'review' && e.touches.length === 1
      ? { x: p.clientX, y: p.clientY } : null;
  };
  const onTouchEnd = (e: React.TouchEvent) => {
    const from = touch.current;
    touch.current = null;
    if (!from) return;
    const p = e.changedTouches[0];
    const forward = (p.clientX - from.x) * (document.documentElement.dir === 'rtl' ? 1 : -1);
    if (forward > 70 && Math.abs(p.clientY - from.y) < 60) accept();
  };

  const close = () => {
    stop();
    if (onClose) onClose();
    else history.back();
  };

  const tooShort = take ? take.duration < minSeconds : false;
  const remaining = Math.max(0, maxSeconds - elapsed);
  const mmss = (s: number) => { const x = Math.ceil(s); return `${Math.floor(x / 60)}:${String(x % 60).padStart(2, '0')}`; };
  const live = phase !== 'review';
  const settingsUrl = cameraSettingsUrl();
  const r = 38;
  const circ = 2 * Math.PI * r;

  // Drawn straight into <body> so it covers the top bar and tabs on every page.
  return createPortal(
    <div className="camfull recorder" role="dialog" aria-modal="true" dir={document.documentElement.dir}
      onTouchStart={onTouchStart} onTouchEnd={onTouchEnd}>
      {phase === 'review' && take ? (
        <TakePreview key={take.url} url={take.url} />
      ) : (
        <video ref={liveRef} className={'cam-video live' + (facing === 'user' ? ' mirror' : '')} autoPlay muted playsInline
          onLoadedMetadata={checkShape} onResize={checkShape} />
      )}
      {live && <div className="cam-shade" />}
      {live && phase !== 'recording' && <div className="cam-grid" />}

      <div className="cam-top">
        <button className="cam-btn" onClick={close} aria-label={t('close')}><X size={22} /></button>
        {live && (
          <span className={'cam-pill' + (phase === 'recording' && remaining <= 10 ? ' warn' : '')}>
            {phase === 'recording' && <span className="rec-dot" />}
            {phase === 'recording' ? (
              <><b>{mmss(remaining)}</b><span className="of">{t('time_left')} · {mmss(maxSeconds)}</span></>
            ) : (
              <span className="of">{t('max_len').replace('{t}', mmss(maxSeconds))}</span>
            )}
          </span>
        )}
        {phase === 'review' && take && <span className="cam-pill">{t('take_n').replace('{n}', String(takes))} · {Math.round(take.duration)}s</span>}
        <SideTag side="candidate" />
      </div>

      {step && <StepBar {...step} onCamera />}

      {live && mode === 'vesume' && script && (
        <div className="cam-prompt">
          <div ref={promptRef} className="prompt-text" style={{ fontSize }}>{script}</div>
        </div>
      )}
      {live && mode === 'vesume' && script && phase === 'idle' && (
        <div className="cam-tune">
          <PaceGauge wpm={wpm} onChange={setPace} seconds={readSeconds} />
          <label>{t('text_size')}<input type="range" min={20} max={46} value={fontSize} onChange={(e) => setFontSize(+e.target.value)} /></label>
        </div>
      )}
      {live && mode === 'reply' && question && (
        <div className="cam-question">
          {job && <div className="q-job">{t('applying_for')} <b><bdi>{job}</bdi></b></div>}
          <div className="q-label">{label || t('question')}</div>
          <p className={question.length > 90 ? 'long' : undefined}>{question}</p>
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
      {phase === 'recording' && paused && (
        <div className="cam-paused" role="status">
          <b>{t('paused_title')}</b>
          <span>{t('paused_text')}</span>
        </div>
      )}
      {live && ready && (phase === 'idle' || phase === 'think') && <div className="cam-hint">{t('tap_to_record')}</div>}
      {live && (error || camera) && (
        <div className="cam-error" role="alert">
          <p>{error || t(cameraMessage(camera!.problem))}{!error && camera!.code && <small dir="ltr"> ({camera!.code} · {runningIn()})</small>}</p>
          <div className="row">
            {camera?.problem === 'denied' && settingsUrl && (
              <a className="btn primary" href={settingsUrl}><Settings size={17} className="ico" /> {t('camera_settings')}</a>
            )}
            <button className="btn" onClick={() => { setError(''); setCamKey((k) => k + 1); }}>{t('camera_retry')}</button>
            {!camera || phoneCameraWorks(camera.problem) ? (
              <label className="btn primary">
                <Camera size={17} className="ico" /> {t('phone_camera')}
                <input type="file" accept="video/*" capture="user" onChange={(e) => e.target.files?.[0] && fromGallery(e.target.files[0])} />
              </label>
            ) : (
              <label className="btn">
                <Upload size={17} className="ico" /> {t('upload_gallery')}
                <input type="file" accept="video/*" onChange={(e) => e.target.files?.[0] && fromGallery(e.target.files[0])} />
              </label>
            )}
          </div>
        </div>
      )}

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
            {interrupted && <div className="note">{t('interrupted_note')}</div>}
            {hitLimit && !interrupted && <div className="note">{t('stopped_at_limit').replace('{t}', mmss(maxSeconds))}</div>}
            {tooShort && <div className="note"><span className="warn-text">{t('aim_min').replace('{n}', String(minSeconds))}</span></div>}
            {sendError && <div className="note" role="alert"><span className="warn-text">{sendError}</span><br />{t('take_kept')}</div>}
            {step && !sending && !sendError && <div className="note">{t('swipe_next')}</div>}
            {sending && <div className="progress"><div style={{ width: `${progress}%` }} /></div>}
            <div className="row">
              <button className="btn ghost" disabled={sending} onClick={retake}>{t('retake')}</button>
              <button className="btn lime" disabled={sending} onClick={accept}>
                {sending ? (progress < 100 ? `${t('uploading')} ${progress}%` : `${t('checking')}…`)
                  : sendError ? t('send_again') : step ? `${t('next')} ${t('arrow')}` : t('use_take')}
              </button>
            </div>
          </div>
        )
      )}
    </div>,
    document.body,
  );
}
