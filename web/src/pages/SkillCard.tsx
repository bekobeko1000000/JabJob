import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { api, linkSource, track } from '../api';
import VideoPlayer from '../components/VideoPlayer';
import { Tag } from '../components/Chips';
import { label, tr } from '../i18n';
import ReportButton from '../components/ReportButton';
import { PageSkeleton } from '../components/ui';

// Screen C9: public skill card, shareable on WhatsApp and social profiles.
export default function SkillCard() {
  const { slug } = useParams();
  const [card, setCard] = useState<any>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    api(`/public/card/${slug}`).then((o) => setCard(o.card)).catch(() => setError(tr('card_missing')));
    track('skill_card_view', { source: linkSource() });
  }, [slug]);
  if (error) return <div className="card narrow error">{error}</div>;
  if (!card) return <PageSkeleton />;
  return (
    <div className="card narrow">
      <VideoPlayer videoId={card.vesume.id} src={card.vesume.play_url} poster={card.vesume.thumb_url} vtt={card.vesume.captions_vtt} stamp={card.vesume.created} className="tall" />
      <h2>{card.name}</h2>
      <div className="muted">{card.roles.join(' · ')} {card.area && `· ${card.area}`}</div>
      <div className="tags">
        {card.skills.map((s: string) => <Tag key={s}>{s}</Tag>)}
        {card.languages.map((l: any) => <Tag key={l.name} tone="good">{l.name}: {label(l.level)}</Tag>)}
      </div>
      <p className="muted small">{tr('made_with')}</p>
      <ReportButton videoId={card.vesume.id} />
    </div>
  );
}
