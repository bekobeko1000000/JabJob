import { useState } from 'react';
import { Copy, ListVideo } from 'lucide-react';
import type { Job } from '../api';
import { useI18n } from '../i18n';
import { shareOrigin } from '../native';
import { copyText } from '../text';

/** The job's second link, for people found on other sites: Vesume and the job's questions in one sitting. */
export default function ScreeningLink({ job, onAddQuestions }: { job: Job; onAddQuestions: () => void }) {
  const { t } = useI18n();
  const [copied, setCopied] = useState('');
  const n = job.questions?.length || 0;
  if (!job.screen_token) return null;
  if (!n)
    return (
      <div className="card screening-link">
        <h3><ListVideo size={18} className="ico" /> {t('screen_link')}</h3>
        <p className="small muted">{t('screen_no_questions')}</p>
        <button className="btn primary" onClick={onAddQuestions}>{t('screen_add_questions')}</button>
      </div>
    );
  const link = `${shareOrigin()}/j/${job.screen_token}`;
  const message = t('screen_message').replace('{title}', job.title).replace('{n}', String(n)).replace('{link}', link);
  const copy = (what: string, text: string) => copyText(text).then((ok) => ok && setCopied(what));
  return (
    <div className="card screening-link">
      <h3><ListVideo size={18} className="ico" /> {t('screen_link')}</h3>
      <p className="small muted">{t('screen_link_help').replace('{n}', String(n))}</p>
      <div className="row">
        <input readOnly value={link} aria-label={t('screen_link')} />
        <button className="btn" onClick={() => copy('link', link)}>{copied === 'link' ? t('copied') : t('copy_link')}</button>
      </div>
      <div className="row wrap">
        <a className="btn" target="_blank" rel="noreferrer" href={`https://wa.me/?text=${encodeURIComponent(message)}`}>WhatsApp</a>
        <button className="btn" onClick={() => copy('message', message)}><Copy size={15} /> {copied === 'message' ? t('copied') : t('screen_copy_message')}</button>
      </div>
      {!!job.screening_open && <p className="small">{t('screen_open_n').replace('{n}', String(job.screening_open))}</p>}
    </div>
  );
}
