import { Briefcase, Video } from 'lucide-react';
import { useI18n } from '../i18n';

export type Side = 'candidate' | 'employer';

/** Which side of JabJob a screen belongs to. Signed in, it is the account's side (it never changes);
 *  signed out, it is who the page is for. Pages for everybody (welcome, terms, support) have none. */
export function sideOf(pathname: string, search: string, role?: string): Side | null {
  // Private links that open without an account, whoever is signed in on this device
  if (/^\/(i|stop)\//.test(pathname)) return 'candidate';
  if (pathname.startsWith('/r/interview/')) return 'employer';
  if (role === 'candidate' || role === 'employer') return role;
  if (pathname === '/login') return new URLSearchParams(search).get('as') === 'employer' ? 'employer' : 'candidate';
  if (/^\/(j|c)\/|^\/jobs$/.test(pathname)) return 'candidate';
  return null;
}

/** The label beside the logo: cobalt "Employer" or lime "Candidate". */
export default function SideTag({ side }: { side: Side }) {
  const { t } = useI18n();
  const Icon = side === 'employer' ? Briefcase : Video;
  return (
    <span className={'side-tag ' + side}>
      <Icon size={13} strokeWidth={2.4} aria-hidden />
      {t(side === 'employer' ? 'side_employer' : 'side_candidate')}
    </span>
  );
}
