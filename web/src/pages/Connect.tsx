import { useState } from 'react';
import type { FormEvent } from 'react';
import { useI18n } from '../i18n';
import { Logo } from '../components/Logo';
import { DEFAULT_SERVER, normaliseServer, openServer, savedServer, setupPush } from '../native';

/** First screen of the installed app: which JabJob server to use. */
export default function Connect() {
  const { t, lang, setLang } = useI18n();
  const [server, setServer] = useState(savedServer());
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const url = normaliseServer(server);
    if (!url) return;
    setBusy(true);
    setError('');
    try {
      // Reachability check only (the server is another origin, so the answer is opaque).
      await fetch(url + '/favicon.svg', { mode: 'no-cors', cache: 'no-store' });
      await setupPush();
      openServer(url);
    } catch {
      setError(t('connect_failed'));
      setBusy(false);
    }
  };

  return (
    <div className="connect">
      <div className="card narrow">
        <div className="brand-hero"><Logo width={150} /></div>
        <p className="muted">{t('connect_intro')}</p>
        <form onSubmit={submit}>
          <label>
            {t('server_address')}
            <input type="url" inputMode="url" autoCapitalize="off" autoCorrect="off" placeholder="https://jobs.example.com"
              value={server} onChange={(e) => setServer(e.target.value)} />
          </label>
          {error && <p className="error">{error}</p>}
          <button className="btn primary block" disabled={busy || !server.trim()}>{busy ? '…' : t('connect')}</button>
        </form>
        {DEFAULT_SERVER && server !== DEFAULT_SERVER && (
          <button className="link" onClick={() => setServer(DEFAULT_SERVER)}>{DEFAULT_SERVER}</button>
        )}
        <button className="link" onClick={() => setLang(lang === 'en' ? 'ar' : 'en')}>{lang === 'en' ? 'عربي' : 'English'}</button>
      </div>
    </div>
  );
}
