import { useState } from 'react';
import { ClipboardPaste } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { isIosApp, linkPath } from '../native';
import { useI18n } from '../i18n';

/** iPhone app: open a job link copied in Safari or WhatsApp (see IphoneSteps in OpenInApp). */
export default function PasteLink() {
  const { t } = useI18n();
  const nav = useNavigate();
  const [typing, setTyping] = useState(false);
  const [text, setText] = useState('');
  const [bad, setBad] = useState(false);
  if (!isIosApp()) return null;

  const open = (value: string) => {
    const path = linkPath(value);
    if (path) nav(path);
    else setBad(true);
    return !!path;
  };
  const paste = async () => {
    setBad(false);
    try {
      if (open(await navigator.clipboard.readText())) return;
    } catch {
      /* the phone's Paste question was refused: they can paste into the box */
    }
    setTyping(true);
  };

  if (!typing) {
    return (
      <button type="button" className="open-in-app paste-link" onClick={paste}>
        <ClipboardPaste size={20} />
        <span>{t('paste_link_ask')}</span>
        <b>{t('paste_link')}</b>
      </button>
    );
  }
  return (
    <form className="card soft-card open-steps paste-link" onSubmit={(e) => (e.preventDefault(), open(text))}>
      <label>
        {t('paste_link_box')}
        <input dir="ltr" inputMode="url" autoCapitalize="off" autoCorrect="off" placeholder="https://app.jabjobs.com/j/…"
          value={text} onChange={(e) => { setText(e.target.value); setBad(false); }} required />
      </label>
      {bad && <p className="error" role="alert">{t('paste_link_bad')}</p>}
      <button className="btn block">{t('paste_link_open')}</button>
    </form>
  );
}
