import type { Video } from '../api';
import { label, useI18n } from '../i18n';

const FLAG_TEXT: Record<string, string> = {
  too_short: 'Short video',
  too_long: 'Long video',
  no_speech: 'No speech heard',
};

// Communication hint shown next to a video. A hint, never a decision.
export default function HintBox({ video, compact = false }: { video: Video; compact?: boolean }) {
  const { t } = useI18n();
  const h = video.hints;
  if (!h || (!h.score && !h.quality_flags.length)) return null;
  return (
    <div className={'hint' + (compact ? ' compact' : '')} title={t('hint_note')}>
      {h.score ? <span className="hint-score">{h.score}</span> : null}
      <span>
        {h.reason || ''}
        {h.language_level && !compact ? ` · ${label(h.language_level)}` : ''}
      </span>
      {h.quality_flags.map((f) => (
        <span key={f} className="tag warn">{FLAG_TEXT[f] || f}</span>
      ))}
    </div>
  );
}
