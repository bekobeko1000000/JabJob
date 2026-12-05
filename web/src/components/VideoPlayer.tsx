import { useEffect, useMemo, useRef, useState } from 'react';
import { serverUrl } from '../api';
import { tr } from '../i18n';

// Plays a video with optional WebVTT captions (given as text by the API).
export default function VideoPlayer({
  src,
  poster,
  vtt,
  autoPlay = false,
  muted = false,
  rate = 1,
  className,
  loop = false,
  controls = true,
}: {
  src: string | null;
  poster?: string | null;
  vtt?: string | false | null;
  autoPlay?: boolean;
  muted?: boolean;
  rate?: number;
  className?: string;
  loop?: boolean;
  controls?: boolean;
}) {
  const ref = useRef<HTMLVideoElement>(null);
  const [isMuted, setMuted] = useState(muted);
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
  useEffect(() => {
    setMuted(muted);
  }, [muted, src]);
  useEffect(() => {
    const v = ref.current;
    if (v && v.textTracks[0]) v.textTracks[0].mode = 'showing';
  }, [trackUrl]);
  if (!src) return <div className={'video-empty ' + (className || '')}>{tr('no_video')}</div>;
  return (
    <div className={'player ' + (className || '')}>
      <video
        ref={ref}
        src={serverUrl(src)}
        poster={poster ? serverUrl(poster) : undefined}
        preload={autoPlay ? 'auto' : 'metadata'}
        playsInline
        autoPlay={autoPlay}
        muted={isMuted}
        loop={loop}
        controls={controls}
        crossOrigin="anonymous"
        onLoadedMetadata={(e) => (e.currentTarget.playbackRate = rate)}
      >
        {trackUrl && <track kind="captions" src={trackUrl} srcLang="en" label={tr('captions')} default />}
      </video>
      {isMuted && autoPlay && (
        <button className="unmute" onClick={() => setMuted(false)} aria-label={tr('unmute')}>
          🔇
        </button>
      )}
    </div>
  );
}
