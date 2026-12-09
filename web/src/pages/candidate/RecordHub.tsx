import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Briefcase, ChevronRight, Languages, MessageSquareReply, Sparkles, Video } from 'lucide-react';
import { api, type Application, type Profile } from '../../api';
import { useI18n } from '../../i18n';
import { PageSkeleton } from '../../components/ui';

/** Centre tab: every kind of video a candidate can record, in one place. */
export default function RecordHub() {
  const { t } = useI18n();
  const [p, setP] = useState<Profile | null>(null);
  const [apps, setApps] = useState<Application[]>([]);
  useEffect(() => {
    api<Profile>('/candidate/profile').then(setP);
    api<{ applications: Application[] }>('/candidate/applications').then((o) => setApps(o.applications || [])).catch(() => undefined);
  }, []);
  if (!p) return <PageSkeleton />;
  const waiting = apps.filter((a) => a.status === 'answer_questions');
  const rows: { to: string; icon: typeof Video; tone: string; title: string; sub: string }[] = [
    ...waiting.map((a) => ({ to: `/me/applications/${a.id}/answer`, icon: MessageSquareReply, tone: 'warn', title: t('answer_questions_for').replace('{job}', a.job.title), sub: t('record_reply_sub') })),
    { to: '/me/vesume/new', icon: Video, tone: 'brand', title: t('record_vesume'), sub: t('record_vesume_sub') },
    { to: '/me/clip?type=language', icon: Languages, tone: 'violet', title: t('clip_language'), sub: t('clip_language_sub') },
    { to: '/me/clip?type=skill', icon: Sparkles, tone: 'violet', title: t('clip_skill'), sub: t('clip_skill_sub') },
    { to: '/me/clip?type=experience', icon: Briefcase, tone: 'violet', title: t('clip_experience'), sub: t('clip_experience_sub') },
  ];
  return (
    <div className="page narrow-page">
      <span className="studio-kicker">{t('tab_record')}</span>
      <h1 className="page-title">{t('record_title')}</h1>
      <p className="muted">{t('record_sub')}</p>
      <div className="list-card">
        {rows.map((r) => (
          <Link key={r.to} className="list-row" to={r.to}>
            <span className={'row-icon ' + r.tone}><r.icon size={19} /></span>
            <span className="row-main"><span className="row-title">{r.title}</span><span className="row-sub">{r.sub}</span></span>
            <ChevronRight size={18} className="chev" />
          </Link>
        ))}
      </div>
      {(p.clips || []).length > 0 && <Link className="btn ghost block" to="/me/profile#clips">{t('my_clips')} ({p.clips!.length})</Link>}
    </div>
  );
}
