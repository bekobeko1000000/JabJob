import { Play, Volume2, VolumeX } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { api, serverUrl } from '../api';
import { tr } from '../i18n';

/** When the video was recorded, shown small in a corner like a camera stamp (viewer's time zone). */
export function stampText(created?: string | null) {
  if (!created) return '';
  const d = new Date(created.replace(' ', 'T') + (created.endsWith('Z') ? '' : 'Z'));
  if (isNaN(+d)) return '';
  const lang = document.documentElement.lang === 'ar' ? 'ar-EG-u-nu-latn' : 'en-GB';
  const day = d.toLocaleDateString(lang, { day: '2-digit', month: 'short', year: 'numeric' });
  const time = d.toLocaleTimeString(lang, { hour: '2-digit', minute: '2-digit', hour12: false });
  return `${day} · ${time}`;
}

// Videos play with sound. The person can turn it off, and that choice holds for every video until
// the app is opened again.
let soundOff = false;
// The installed app may start a video with sound by itself; a browser may not until the person taps.
// Set once this browser has refused.
let needsTap = false;

// Plays a video with optional WebVTT captions (given as text by the API).
export default function VideoPlayer({
  src: given,
  videoId,
  poster,
  vtt,
  autoPlay = false,
  rate = 1,
  className,
  loop = false,
  controls = true,
  stamp,
  processing: givenProcessing,
}: {
  src: string | null;
  /** Lets the player ask the server for a fresh link: play links end after an hour, and a new
   *  recording moves to its MP4 copy within a minute or so */
  videoId?: number;
  poster?: string | null;
  vtt?: string | false | null;
  autoPlay?: boolean;
  rate?: number;
  className?: string;
  loop?: boolean;
  controls?: boolean;
  /** Recording date/time (API `created`, UTC) shown as a small stamp */
  stamp?: string | null;
  /** The server's compression state (API `processing`): 'pending' means an MP4 copy is on its way */
  processing?: string | null;
}) {
  const box = useRef<HTMLDivElement>(null);
  const ref = useRef<HTMLVideoElement>(null);
  const [fresh, setFresh] = useState<{ play_url: string; processing: string | null } | null>(null);
  const src = fresh?.play_url || given;
  const processing = fresh ? fresh.processing : givenProcessing;
  const refreshed = useRef(false); // asked for a fresh link once already
  const [isMuted, setMuted] = useState(soundOff);
  const [failed, setFailed] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const trackUrl = useMemo(
    () => (vtt ? URL.createObjectURL(new Blob([vtt], { type: 'text/vtt' })) : null),
    [vtt],
  );
  useEffect(() => () => {
    if (trackUrl) URL.revokeObjectURL(trackUrl);
  }, [trackUrl]);
  useEffect(() => {
    if (ref.current) ref.current.playbackRate = rate;
  }, [rate, src]);
  // iPhone only autoplays a silent video when its muted *attribute* is set before play();
  // React sets just the property, so set both.
  const silence = (v: HTMLVideoElement, off: boolean) => {
    v.muted = off;
    v.toggleAttribute('muted', off);
    setMuted(off);
  };
  /** Play with sound; where the browser refuses that, play silently until the first tap. */
  const start = (v: HTMLVideoElement) => {
    silence(v, soundOff);
    v.play().catch((e: Error) => {
      if (ref.current !== v || e.name !== 'NotAllowedError' || v.muted) return;
      needsTap = true;
      silence(v, true);
      v.play().catch(() => setPlaying(false));
    });
  };
  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    if (autoPlay) start(v);
    else {
      silence(v, soundOff);
      if (!v.paused) v.pause();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoPlay, src, attempt, failed]);
  // A browser that wants a tap first: the first tap anywhere turns the sound on. Each video needs its
  // own permission, so the next card's video, waiting underneath, is unlocked by the same touch.
  useEffect(() => {
    const onTap = (e: Event) => {
      const v = ref.current;
      if (!v || !needsTap || soundOff) return;
      if (!autoPlay) {
        if (v.paused && !controls) { v.play().catch(() => {}); v.pause(); }
      } else if (e.type === 'click' && v.muted && !(e.target as Element).closest?.('.unmute')) {
        // This tap was for the sound: it must not pause the video as well
        if (box.current?.contains(e.target as Node)) e.stopPropagation();
        start(v);
      }
    };
    document.addEventListener('click', onTap, true);
    document.addEventListener('touchend', onTap, true);
    return () => {
      document.removeEventListener('click', onTap, true);
      document.removeEventListener('touchend', onTap, true);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoPlay, controls]);
  // Now that decks have sound: no voices from an app that is in the background
  useEffect(() => {
    if (!autoPlay || controls) return;
    let was = false;
    const onVis = () => {
      const v = ref.current;
      if (!v) return;
      if (document.visibilityState === 'hidden') { was = !v.paused; v.pause(); }
      else if (was) start(v);
    };
    document.addEventListener('visibilitychange', onVis);
    return () => document.removeEventListener('visibilitychange', onVis);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoPlay, controls]);
  useEffect(() => setFailed(false), [src]);
  useEffect(() => {
    setFresh(null);
    refreshed.current = false;
  }, [given]);
  // Only say "being prepared" when the server is still converting it; otherwise say it failed and offer a retry
  const preparing = processing === 'pending' || (processing === undefined && /\.webm(\?|$)/i.test(src || ''));
  /** Fetch the current link. True when there is a new file (or a renewed link, the first time) to try. */
  const refresh = async (force = false) => {
    if (!videoId) return false;
    try {
      const now = await api<{ play_url: string; processing: string | null }>(`/videos/${videoId}/link`);
      const file = (u: string | null) => (u || '').split('?')[0];
      const converted = processing === 'pending' && now.processing !== 'pending';
      if (!force && refreshed.current && !converted && file(now.play_url) === file(src)) return false;
      refreshed.current = true;
      setFresh(now);
      setFailed(false);
      setAttempt((n) => n + 1);
      return true;
    } catch {
      return false;
    }
  };
  const onError = async () => {
    if (refreshed.current || !(await refresh())) setFailed(true);
  };
  // Still being converted: look again every few seconds, and show it as soon as it is ready
  useEffect(() => {
    if (!failed || !preparing || !videoId) return;
    let tries = 0;
    const timer = setInterval(() => {
      if (++tries > 60) clearInterval(timer);
      else if (document.visibilityState === 'visible') refresh();
    }, 4000);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [failed, preparing, videoId, src]);
  // On a swipe card the name and buttons cover the bottom of the video, where phones put captions:
  // there we show them ourselves, just above the name.
  const [caption, setCaption] = useState<{ text: string; bottom: number } | null>(null);
  useEffect(() => {
    const text = ref.current?.textTracks[0];
    if (!text) return;
    text.mode = controls ? 'showing' : 'hidden';
    setCaption(null);
    if (controls) return;
    const show = () => {
      const cue = text.activeCues?.[0] as VTTCue | undefined;
      const info = box.current?.parentElement?.querySelector<HTMLElement>('.card-info');
      const bottom = (info?.offsetHeight || 0) + 4;
      // Not on a small phone where the question and the name leave no room
      const room = (box.current?.offsetHeight || 0) - bottom > 150;
      setCaption(cue && room ? { text: cue.text, bottom } : null);
    };
    show();
    text.addEventListener('cuechange', show);
    return () => text.removeEventListener('cuechange', show);
  }, [trackUrl, attempt, failed, controls]);
  if (!src) return <div className={'video-empty ' + (className || '')}>{tr('no_video')}</div>;
  // The phone can't play this file (e.g. an iPhone and a WebM that is still being converted)
  if (failed) {
    return (
      <div className={'video-empty ' + (className || '')}>
        <span>{preparing ? tr('video_preparing') : tr('video_cant_play')}</span>
        <button type="button" className="btn small-btn soft" onClick={async () => { if (!(await refresh(true))) { setFailed(false); setAttempt((n) => n + 1); } }}>{tr('retry_video')}</button>
      </div>
    );
  }
  return (
    <div ref={box} className={'player ' + (className || '')} data-controls={controls ? '1' : '0'}>
      <video
        key={attempt}
        ref={ref}
        src={serverUrl(src)}
        poster={poster ? serverUrl(poster) : undefined}
        preload={autoPlay ? 'auto' : 'metadata'}
        playsInline
        autoPlay={autoPlay}
        muted={isMuted}
        loop={loop}
        controls={controls}
        onLoadedMetadata={(e) => (e.currentTarget.playbackRate = rate)}
        onError={onError}
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
      >
        {trackUrl && <track kind="captions" src={trackUrl} srcLang="en" label={tr('captions')} default />}
      </video>
      {!controls && (
        // No controls (swipe deck): tap the video to play or pause it
        <div className={'tap-play' + (playing ? ' on' : '')} role="button" aria-label={tr('play')}
          onClick={() => { const v = ref.current; if (!v) return; if (v.paused) v.play().catch(() => {}); else v.pause(); }}>
          {!playing && <span className="tap-play-icon"><Play size={30} fill="currentColor" /></span>}
        </div>
      )}
      {caption && <div className="deck-caption" style={{ bottom: caption.bottom }} dir="auto"><span>{caption.text}</span></div>}
      {stamp && stampText(stamp) && <span className="video-stamp" dir="ltr">{stampText(stamp)}</span>}
      {(!controls || (isMuted && autoPlay)) && (
        <button type="button" className="unmute" aria-label={tr(isMuted ? 'unmute' : 'mute')}
          onClick={() => {
            const v = ref.current;
            if (!v) return;
            soundOff = !isMuted;
            silence(v, soundOff);
            if (!soundOff && autoPlay && v.paused) start(v);
          }}>
          {isMuted ? <VolumeX size={20} /> : <Volume2 size={20} />}
        </button>
      )}
    </div>
  );
}
