import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, type Profile, type Video } from '../../api';
import VideoPlayer from '../../components/VideoPlayer';
import HintBox from '../../components/HintBox';
import { useI18n } from '../../i18n';

export default function CandidateHome() {
  const { t } = useI18n();
  const [videos, setVideos] = useState<Video[]>([]);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [copied, setCopied] = useState(false);
  const load = () => {
    api<{ videos: Video[] }>('/candidate/videos').then((o) => setVideos(o.videos.filter((v) => v.kind === 'vesume')));
    api<Profile>('/candidate/profile').then(setProfile);
  };
  useEffect(() => {
    load();
  }, []);

  const del = async (id: number) => {
    if (!confirm('Delete this video for good?')) return;
    await api(`/candidate/videos/${id}/delete`, {});
    load();
  };
  const cardUrl = profile ? `${location.origin}/card/${profile.skill_card_slug}` : '';
  const published = videos.some((v) => v.state === 'published');

  return (
    <div className="page">
      <div className="page-head">
        <h2>{t('my_vesumes')}</h2>
        <Link className="btn primary" to="/me/vesume/new">🎥 {t('record_vesume')}</Link>
      </div>
      {!profile?.role_ids.length && (
        <Link to="/me/profile" className="banner">Add your skill tags so employers can find you →</Link>
      )}
      {videos.length === 0 && <p className="muted">No Vesume yet. It takes about 2 minutes.</p>}
      <div className="grid">
        {videos.map((v) => (
          <div key={v.id} className="card">
            <VideoPlayer src={v.play_url} poster={v.thumb_url} vtt={v.captions_vtt} className="tall" />
            <div className="row between">
              <strong>{v.role?.name}</strong>
              <span className={'tag ' + (v.state === 'published' ? 'good' : 'muted')}>{v.state === 'published' ? t('published') : 'Draft'}</span>
            </div>
            <HintBox video={v} />
            {v.feedback && <p className="small"><b>{t('feedback_private')}:</b> {v.feedback}</p>}
            <button className="link danger" onClick={() => del(v.id)}>{t('delete')}</button>
          </div>
        ))}
      </div>
      {profile && published && (
        <div className="card">
          <h3>{t('skill_card')}</h3>
          <p className="muted small">Share your best Vesume on WhatsApp or your social profiles.</p>
          <div className="row">
            <input readOnly value={cardUrl} />
            <button className="btn" onClick={() => navigator.clipboard.writeText(cardUrl).then(() => setCopied(true))}>
              {copied ? t('copied') : t('copy_link')}
            </button>
            <a className="btn" href={`https://wa.me/?text=${encodeURIComponent('My JabJob skill card: ' + cardUrl)}`} target="_blank" rel="noreferrer">WhatsApp</a>
          </div>
        </div>
      )}
      <p><Link to="/me/profile">✏️ {t('my_profile')}</Link></p>
    </div>
  );
}
