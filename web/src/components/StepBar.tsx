import { useI18n } from '../i18n';

/** Where the candidate is in the guided flow: one piece per step and "2/4". */
export default function StepBar({ n, total, onCamera }: { n: number; total: number; onCamera?: boolean }) {
  const { t } = useI18n();
  if (total < 2) return null;
  const text = t('step_n_of').replace('{n}', String(n)).replace('{total}', String(total));
  return (
    <div className={'step-bar' + (onCamera ? ' on-camera' : '')} role="img" aria-label={text}>
      {Array.from({ length: total }, (_, i) => <i key={i} className={i + 1 < n ? 'done' : i + 1 === n ? 'now' : ''} />)}
      <b dir="ltr">{n}/{total}</b>
    </div>
  );
}
