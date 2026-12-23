import { useState } from 'react';
import { Play } from 'lucide-react';
import { serverUrl, type Video } from '../api';
import { useI18n } from '../i18n';
import VideoPlayer from './VideoPlayer';

/** State for a video that starts as a small picture beside the person's name and opens full width when tapped. */
export function useVideoThumb(video?: Partial<Video> | null) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const thumb = !open && video?.play_url ? (
    <button type="button" className="vthumb" aria-label={t('play')} onClick={() => setOpen(true)}
      style={video.thumb_url ? { backgroundImage: `url(${serverUrl(video.thumb_url)})` } : undefined}>
      <span><Play size={17} fill="currentColor" /></span>
    </button>
  ) : null;
  const player = open || !video?.play_url
    ? <VideoPlayer videoId={video?.id} src={video?.play_url || null} poster={video?.thumb_url} vtt={video?.captions_vtt} processing={video?.processing} stamp={video?.created} autoPlay={open} />
    : null;
  return { thumb, player };
}
