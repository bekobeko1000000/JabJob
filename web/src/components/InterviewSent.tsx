import { CheckCircle2 } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useI18n } from '../i18n';

/** The end of the guided flow: nothing left to do. */
export default function InterviewSent({ title, employer }: { title: string; employer?: string | null }) {
  const { t } = useI18n();
  return (
    <div className="page narrow-page interview-sent">
      <CheckCircle2 size={64} className="ico-done" />
      <h1 className="page-title">{t('sent_title')}</h1>
      <p>
        {t('sent_text').split(/(\{employer\}|\{title\})/).map((x, i) => (
          // Isolated, so an English name doesn't reorder an Arabic sentence
          x === '{employer}' ? <bdi key={i}>{employer || t('the_employer')}</bdi> : x === '{title}' ? <bdi key={i}>{title}</bdi> : x
        ))}
      </p>
      <Link className="btn primary block" to="/me/applications">{t('my_applications')}</Link>
    </div>
  );
}
