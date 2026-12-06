import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BadgeCheck } from 'lucide-react';
import { api, serverUrl } from '../api';
import { useI18n } from '../i18n';
import { Avatar } from './ui';

interface Top { id: number; name: string; slug: string; open_jobs: number; verified: boolean; logo: string | null }

/** "Top employers" strip on the Jobs tab: companies JabJob features, with their open jobs. */
export default function TopEmployers() {
  const { t } = useI18n();
  const [list, setList] = useState<Top[]>([]);
  useEffect(() => { api<{ employers: Top[] }>('/public/top-employers').then((o) => setList(o.employers)).catch(() => {}); }, []);
  if (!list.length) return null;
  return (
    <section className="top-employers">
      <div className="section-head"><h3>{t('top_employers')}</h3></div>
      <div className="h-scroll">
        {list.map((e) => (
          <Link key={e.id} to={`/c/${e.slug}`} className="top-emp">
            <Avatar name={e.name} src={serverUrl(e.logo)} size={52} />
            <span className="top-emp-name">{e.name} {e.verified && <BadgeCheck size={13} className="verified" />}</span>
            <span className="muted small">{t('n_open_jobs').replace('{n}', String(e.open_jobs))}</span>
          </Link>
        ))}
      </div>
    </section>
  );
}
