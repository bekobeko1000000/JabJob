import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BadgeCheck, MessageCircle } from 'lucide-react';
import { api } from '../../api';
import { useAuth } from '../../auth';
import { useI18n } from '../../i18n';
import { ago, Avatar, EmptyState, PageSkeleton, usePoll } from '../../components/ui';
import { serverUrl } from '../../api';

export interface ThreadHead {
  applicant_id: number;
  job: { id: number; title: string };
  other: { name: string; photo: string | null; verified?: boolean };
  status: string;
  can_send: boolean;
  blocked?: boolean;
  blocked_by_me?: boolean;
  last?: { body: string; side: string; date: string };
  unread?: number;
}

export default function Chats() {
  const { me, setUnreadChats } = useAuth();
  const { t, lang } = useI18n();
  const [threads, setThreads] = useState<ThreadHead[] | null>(null);
  const [q, setQ] = useState('');
  const load = () =>
    api<{ threads: ThreadHead[]; unread: number }>('/chats').then((x) => {
      setThreads(x.threads);
      setUnreadChats(x.unread);
    });
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  usePoll(load, 15000);
  if (!threads) return <PageSkeleton />;
  const mine = me?.role === 'employer' ? 'employer' : 'candidate';
  const fresh = threads.filter((x) => !x.last && !x.blocked);
  const shown = threads.filter((x) => (q || x.last || x.blocked) && (!q || (x.other.name + ' ' + x.job.title).toLowerCase().includes(q.toLowerCase())));
  return (
    <div className="page narrow-page">
      <h1 className="page-title">{t('tab_messages')}</h1>
      {threads.length > 4 && (
        <input className="search-input" placeholder={t('search_chats')} value={q} onChange={(e) => setQ(e.target.value)} />
      )}
      {threads.length === 0 ? (
        <EmptyState
          icon={<MessageCircle size={34} />}
          title={t('chats_empty')}
          text={t(mine === 'employer' ? 'chats_empty_employer' : 'chats_empty_candidate')}
        />
      ) : (
        <>
        {fresh.length > 0 && !q && (
          <>
            <h4 className="section-label">{t('new_matches')} <span className="count-badge">{fresh.length}</span></h4>
            <div className="story-row match-row">
              {fresh.map((x) => (
                <Link key={x.applicant_id} className="story fresh" to={`/messages/${x.applicant_id}`}>
                  <span className="story-ring"><Avatar name={x.other.name} src={serverUrl(x.other.photo)} size={64} /></span>
                  <span className="story-name">{x.other.name.split(' ')[0]}</span>
                  <span className="story-job">{x.job.title}</span>
                </Link>
              ))}
            </div>
          </>
        )}
        {shown.length > 0 && <h4 className="section-label">{t('messages_list')}</h4>}
        <div className="list-card">
          {shown.map((x) => (
            <Link key={x.applicant_id} to={`/messages/${x.applicant_id}`} className={'list-row chat-row' + (x.unread ? ' unread' : '')}>
              <Avatar name={x.other.name} src={serverUrl(x.other.photo)} size={48} />
              <span className="row-main">
                <span className="row-title">
                  {x.other.name} {x.other.verified && <BadgeCheck size={15} className="verified" />}
                </span>
                <span className="row-job">{x.job.title}</span>
                <span className="row-sub one-line">
                  {x.last?.side === mine ? `${t('you')}: ` : ''}
                  {x.last?.body}
                </span>
              </span>
              <span className="row-meta col-meta">
                {ago(x.last?.date, lang)}
                {!!x.unread && <span className="count-badge">{x.unread}</span>}
              </span>
            </Link>
          ))}
        </div>
        </>
      )}
    </div>
  );
}
