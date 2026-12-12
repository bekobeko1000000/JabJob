import { useEffect, useState } from 'react';
import { BookmarkPlus, ListChecks, Trash2 } from 'lucide-react';
import { api, type Job, type QuestionSet } from '../api';
import { useI18n } from '../i18n';
import { useToast } from './ui';

/** Saved video-question sets: reuse a set on this job in one tap, or save this job's questions as a set. */
export default function QuestionSets({ job, onApplied }: { job: Job; onApplied: (j: Job) => void }) {
  const { t } = useI18n();
  const toast = useToast();
  const [sets, setSets] = useState<QuestionSet[]>([]);
  const [name, setName] = useState('');
  const [saving, setSaving] = useState(false);
  const load = () => api<{ sets: QuestionSet[] }>('/employer/question-sets').then((o) => setSets(o.sets)).catch(() => undefined);
  useEffect(() => { load(); }, []);
  const apply = async (s: QuestionSet) => {
    try {
      const out = await api<{ job: Job }>(`/employer/jobs/${job.id}/question-sets/${s.id}/apply`, {});
      onApplied(out.job);
      toast(t('qset_applied').replace('{name}', s.name));
    } catch (e: any) { toast(e.message, 'bad'); }
  };
  const save = async () => {
    try {
      await api('/employer/question-sets', { name: name.trim() || job.title, job_id: job.id });
      setName('');
      setSaving(false);
      toast(t('qset_saved'));
      load();
    } catch (e: any) { toast(e.message, 'bad'); }
  };
  const remove = async (s: QuestionSet) => {
    await api(`/employer/question-sets/${s.id}/delete`, {});
    load();
  };
  return (
    <div className="qsets">
      <div className="small row between"><b><ListChecks size={15} className="ico" /> {t('qset_title')}</b>
        {(job.questions || []).length > 0 && !saving && (
          <button type="button" className="btn tiny soft" onClick={() => setSaving(true)}><BookmarkPlus size={14} /> {t('qset_save')}</button>
        )}
      </div>
      {saving && (
        <div className="row gap-s">
          <input className="grow" value={name} maxLength={80} placeholder={t('qset_name')} onChange={(e) => setName(e.target.value)} />
          <button type="button" className="btn primary small-btn" onClick={save}>{t('save')}</button>
        </div>
      )}
      {sets.length === 0 ? <p className="muted small">{t('qset_empty')}</p> : (
        <ul className="qset-list">
          {sets.map((s) => (
            <li key={s.id}>
              <button type="button" className="qset" onClick={() => apply(s)} title={s.questions.map((q) => q.text).join('\n')}>
                <b>{s.name}</b> <span className="muted small">{t('qset_n').replace('{n}', String(s.questions.length))}</span>
              </button>
              <button type="button" className="link danger" aria-label={t('delete')} onClick={() => remove(s)}><Trash2 size={14} /></button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
