import type { Video } from '../api';
import { label, useI18n, tr, type Key } from '../i18n';

const FLAG_TEXT: Record<string, Key> = {
  too_short: 'flag_too_short',
  too_long: 'flag_too_long',
  no_speech: 'flag_no_speech',
};

// Communication hint shown next to a video. A hint, never a decision.
export default function HintBox({ video, compact = false }: { video: Video; compact?: boolean }) {
  const { t } = useI18n();
  const h = video.hints;
  if (!video.script_ai && (!h || (!h.score && !h.quality_flags.length))) return null;
  return (
    <div className={'hint' + (compact ? ' compact' : '')} title={t('hint_note')}>
      {h?.score ? <span className="hint-score">{h.score}</span> : null}
      {h && (h.score || h.quality_flags.length) ? (
        <span>
          {h.reason || ''}
          {h.language_level && !compact ? ` · ${label(h.language_level)}` : ''}
        </span>
      ) : null}
      {video.script_ai && <span className="tag info">{t('script_ai_tag')}</span>}
      {(h?.quality_flags || []).map((f) => (
        <span key={f} className="tag warn">{FLAG_TEXT[f] ? tr(FLAG_TEXT[f]) : f}</span>
      ))}
    </div>
  );
}
