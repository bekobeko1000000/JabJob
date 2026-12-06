import { VolumeX } from 'lucide-react';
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
  const [failed, setFailed] = useState(false);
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
    setFailed(false);
  }, [muted, src]);
  useEffect(() => {
    const v = ref.current;
    if (v && v.textTracks[0]) v.textTracks[0].mode = 'showing';
  }, [trackUrl]);
  if (!src) return <div className={'video-empty ' + (className || '')}>{tr('no_video')}</div>;
  // The phone can't play this file (e.g. an iPhone and a WebM that is still being converted)
  if (failed) return <div className={'video-empty ' + (className || '')}>{tr('video_preparing')}</div>;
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
        onError={() => setFailed(true)}
      >
        {trackUrl && <track kind="captions" src={trackUrl} srcLang="en" label={tr('captions')} default />}
      </video>
      {isMuted && autoPlay && (
        <button className="unmute" onClick={() => setMuted(false)} aria-label={tr('unmute')}>
          <VolumeX size={18} />
        </button>
      )}
    </div>
  );
}
