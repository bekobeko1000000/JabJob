import type { ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { useI18n } from '../i18n';

interface Action { label: string; onClick: () => void }

/** "It's a match": both sides said yes. Shown to the employer on the deck and to the candidate once. */
export default function MatchScreen({ left, right, text, primary, secondary }: {
  left: ReactNode; right: ReactNode; text: string; primary: Action; secondary: Action;
}) {
  const { t } = useI18n();
  return createPortal(
    <div className="match-screen" role="dialog" aria-modal="true" aria-label={t('its_a_match')}>
      <div className="match-burst" aria-hidden="true" />
      <h2 className="match-title">{t('its_a_match')}</h2>
      <p className="match-text">{text}</p>
      <div className="match-faces">
        <span className="match-face-wrap l">{left}</span>
        <span className="match-face-wrap r">{right}</span>
      </div>
      <button className="btn lime block big" onClick={primary.onClick}>{primary.label}</button>
      <button className="btn ghost block on-dark" onClick={secondary.onClick}>{secondary.label}</button>
    </div>,
    document.body,
  );
}
