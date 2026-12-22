import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { api } from '../../api';
import { useI18n } from '../../i18n';

/** "Do not contact me again" from an invitation email. A button, because mail scanners open links. */
export default function StopInvites() {
  const { token } = useParams();
  const { t } = useI18n();
  const [done, setDone] = useState(false);
  const [error, setError] = useState('');
  const stop = () => api(`/public/cv-invite/${token}/stop`, {}).then(() => setDone(true)).catch(() => setError(t('try_again')));
  return (
    <div className="card narrow">
      <h2>{t('stop_title')}</h2>
      {done ? <p className="success">✓ {t('stop_done')}</p> : (
        <>
          <p>{t('stop_help')}</p>
          <button className="btn primary block" onClick={stop}>{t('stop_button')}</button>
        </>
      )}
      {error && <p className="error">{error}</p>}
    </div>
  );
}
