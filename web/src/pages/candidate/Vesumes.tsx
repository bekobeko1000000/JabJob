import { useEffect, useState } from 'react';
import { shareOrigin } from '../../native';
import { Link } from 'react-router-dom';
import { Clapperboard, Copy, Star, Trash2, Video as VideoIcon } from 'lucide-react';
import { api, type Profile, type Video } from '../../api';
import VideoPlayer from '../../components/VideoPlayer';
import HintBox from '../../components/HintBox';
import ShareVideo from '../../components/ShareVideo';
import { useI18n, tr } from '../../i18n';
import { EmptyState, PageSkeleton, useToast } from '../../components/ui';
import { copyText } from '../../text';

/** All the candidate's Vesumes: watch, pick the main one, delete, share the skill card. */
export default function Vesumes() {
  const { t } = useI18n();
  const toast = useToast();
  const [videos, setVideos] = useState<Video[] | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [sharing, setSharing] = useState<number | null>(null);
  const load = () => {
    api<{ videos: Video[] }>('/candidate/videos').then((o) => setVideos(o.videos.filter((v) => v.kind === 'vesume')));
    api<Profile>('/candidate/profile').then(setProfile);
  };
  useEffect(() => {
    load();
  }, []);

  const del = async (id: number) => {
    if (!confirm(tr('delete_video_q'))) return;
    await api(`/candidate/videos/${id}/delete`, {});
    toast(t('deleted'));
    load();
  };
  const makeMain = async (id: number) => {
    await api(`/candidate/videos/${id}/main`, {});
    setProfile((p) => p && { ...p, main_vesume_id: id });
    toast(t('main_set'));
  };
  if (!videos) return <PageSkeleton />;
  const cardUrl = profile ? `${shareOrigin()}/card/${profile.skill_card_slug}` : '';
  const published = videos.filter((v) => v.state === 'published');
  const mainId = profile?.main_vesume_id || null;

  return (
    <div className="page">
      <div className="page-head">
        <h1 className="page-title">{t('my_vesumes')}</h1>
        <Link className="btn primary" to="/me/vesume/new"><VideoIcon size={18} /> {t('record_vesume')}</Link>
      </div>
      {!profile?.role_ids.length && <Link to="/me/profile" className="banner">{tr('add_tags_banner')}</Link>}
      {videos.length === 0 && (
        <EmptyState icon={<VideoIcon size={34} />} title={t('no_vesume_title')} text={tr('no_vesume_yet')}
          action={<Link className="btn primary" to="/me/vesume/new">{t('record_vesume')}</Link>} />
      )}
      <div className="grid">
        {videos.map((v) => {
          const isMain = v.id === mainId || (!mainId && published.length === 1 && v.state === 'published');
          return (
            <div key={v.id} className={'card vesume-card' + (isMain ? ' main' : '')}>
              <VideoPlayer videoId={v.id} src={v.play_url} poster={v.thumb_url} vtt={v.captions_vtt} stamp={v.created} className="tall" />
              <div className="row between">
                <strong>{v.role?.name}</strong>
                <span className={'tag ' + (v.state === 'published' ? 'good' : v.state === 'hidden' ? 'warn' : 'muted')}>
                  {v.state === 'published' ? t('published') : v.state === 'hidden' ? tr('hidden_by_jabjob') : tr('draft')}
                </span>
              </div>
              <HintBox video={v} />
              {v.feedback && <p className="small"><b>{t('feedback_private')}:</b> {v.feedback}</p>}
              <div className="row between">
                {v.state === 'published' &&
                  (isMain ? (
                    <span className="main-badge"><Star size={15} fill="currentColor" /> {t('main_vesume')}</span>
                  ) : (
                    <button className="btn small-btn ghost" onClick={() => makeMain(v.id)}><Star size={15} /> {t('make_main')}</button>
                  ))}
                <button className="btn small-btn ghost danger" onClick={() => del(v.id)}><Trash2 size={15} /> {t('delete')}</button>
              </div>
              {v.state === 'published' && (
                <button className="btn soft share-video-btn" onClick={() => setSharing(v.id)}>
                  <Clapperboard size={17} /> {t('share_video')}
                </button>
              )}
            </div>
          );
        })}
      </div>
      {sharing && <ShareVideo videoId={sharing} open onClose={() => setSharing(null)} />}
      {profile && published.length > 0 && (
        <div className="card">
          <h3>{t('skill_card')}</h3>
          <p className="muted small">{tr('share_best')}</p>
          <div className="row">
            <input readOnly aria-label={t('skill_card')} value={cardUrl} />
            <button className="btn" onClick={() => copyText(cardUrl).then((ok) => toast(t(ok ? 'copied' : 'copy_failed'), ok ? 'good' : 'bad'))}>
              <Copy size={16} /> {t('copy_link')}
            </button>
            <a className="btn" href={`https://wa.me/?text=${encodeURIComponent(tr('my_card_wa') + cardUrl)}`} target="_blank" rel="noreferrer">WhatsApp</a>
          </div>
        </div>
      )}
    </div>
  );
}
