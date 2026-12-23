import { Link } from 'react-router-dom';
import { useI18n } from '../i18n';
import { hidePlanSales } from '../native';

// An error line; when the server says the plan's limit is reached, link to the plans.
export default function ErrorNote({ error }: { error: string }) {
  const { t } = useI18n();
  if (!error) return null;
  return (
    <p className="error">
      {error}
      {/plan/i.test(error) && !hidePlanSales() && (
        <>
          {' '}
          <Link to="/employer/plan">{t('plan_see')} {t('arrow')}</Link>
        </>
      )}
    </p>
  );
}
