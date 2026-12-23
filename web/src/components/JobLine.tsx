import { useI18n } from '../i18n';

/** "Applying for: Business Development Manager · SBS". On every step, so nobody wonders which job this is. */
export default function JobLine({ title, employer }: { title: string; employer?: string | null }) {
  const { t } = useI18n();
  return <p className="job-line">{t('applying_for')} <b><bdi>{title}</bdi></b>{employer ? <> · <bdi>{employer}</bdi></> : null}</p>;
}
