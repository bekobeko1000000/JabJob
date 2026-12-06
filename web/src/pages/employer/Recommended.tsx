import { useEffect, useState } from 'react';
import { Check, Send, Sparkles } from 'lucide-react';
import { api, ApiError, serverUrl, type CandidateCard } from '../../api';
import { useI18n } from '../../i18n';
import { Avatar, useToast } from '../../components/ui';

type Rec = CandidateCard & { invited?: boolean };

/** Best-matching people from the talent pool who have not applied yet, with "Invite to apply". */
export default function Recommended({ jobId }: { jobId: number }) {
  const { t } = useI18n();
  const toast = useToast();
  const [list, setList] = useState<Rec[] | null>(null);
  useEffect(() => { api<{ candidates: Rec[] }>(`/employer/jobs/${jobId}/recommended`).then((o) => setList(o.candidates)).catch(() => setList([])); }, [jobId]);
  if (!list || list.length === 0) return null;
  const invite = async (c: Rec) => {
    try {
      await api(`/employer/jobs/${jobId}/invite`, { candidate_id: c.id });
      setList(list.map((x) => (x.id === c.id ? { ...x, invited: true } : x)));
      toast(t('invite_sent_to').replace('{name}', c.name), 'good');
    } catch (e) { toast((e as ApiError).message, 'bad'); }
  };
  return (
    <div className="card recommended">
      <h3><Sparkles size={18} /> {t('recommended')}</h3>
      <p className="muted small">{t('recommended_note')}</p>
      <div className="list-card flat">
        {list.map((c) => (
          <div key={c.id} className="list-row rec-row">
            {c.vesume?.thumb_url
              ? <img className="rec-thumb" src={serverUrl(c.vesume.thumb_url)} alt="" />
              : <Avatar name={c.name} size={44} />}
            <span className="row-main">
              <span className="row-title">{c.name}</span>
              <span className="row-sub">{[c.roles?.[0], c.area].filter(Boolean).join(' · ')}</span>
            </span>
            {c.match && <span className="match-pill high">{c.match.score}%</span>}
            {c.invited
              ? <span className="tag good"><Check size={13} /> {t('invited')}</span>
              : <button className="btn small-btn soft" onClick={() => invite(c)}><Send size={14} /> {t('invite_apply')}</button>}
          </div>
        ))}
      </div>
    </div>
  );
}
