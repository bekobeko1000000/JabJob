import { ShieldAlert } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../auth';
import { useI18n } from '../i18n';

/** A page for the other side of JabJob. Employers never record answers and candidates never manage jobs,
 *  and a phone number is on one side only, so going on takes another number. */
export default function OtherSide({ need }: { need: 'candidate' | 'employer' }) {
  const { me, logout } = useAuth();
  const { t } = useI18n();
  const loc = useLocation();
  const cand = need === 'candidate';
  return (
    <div className="card narrow other-side">
      <ShieldAlert size={40} />
      <h2>{t(cand ? 'other_side_cand_title' : 'other_side_emp_title')}</h2>
      <p>{t(cand ? 'other_side_cand_text' : 'other_side_emp_text').replace('{name}', me?.company?.name || me?.name || '')}</p>
      <button className="btn primary block" onClick={() => void logout(`/login?as=${need}&next=${encodeURIComponent(loc.pathname + loc.search)}`)}>
        {t(cand ? 'sign_in_as_candidate' : 'sign_in_as_employer')}
      </button>
      <Link className="btn ghost block" to={cand ? '/employer' : '/me'}>{t(cand ? 'back_to_employer' : 'back_to_candidate')}</Link>
    </div>
  );
}
