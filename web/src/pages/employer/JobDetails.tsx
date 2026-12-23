import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Trash2, Video as VideoIcon } from 'lucide-react';
import { api, uploadVideo, type Catalog, type Job, type UploadInstructions, type Video } from '../../api';
import Recorder, { type Take } from '../../components/Recorder';
import VideoPlayer from '../../components/VideoPlayer';
import { label, useI18n } from '../../i18n';
import { htmlToText, textToHtml } from '../../text';
import { useToast } from '../../components/ui';
import SearchPicker, { titleOptions } from '../../components/SearchPicker';

/** All job fields in one form (the chat fills most of them; this is for checking and fixing). */
export function JobDetailsForm({ job, catalog, onSaved, onCancel }: { job: Job; catalog: Catalog; onSaved: (j: Job) => void; onCancel: () => void }) {
  const { t } = useI18n();
  const [f, setF] = useState({
    title: job.title, category_id: job.category?.id || '', role_id: job.role?.id || '', area_id: job.area?.id || '',
    career_level: job.career_level || '', education_level: job.education_level || '', workplace: job.workplace || 'onsite',
    availability: job.availability || '', years_min: job.years_min ?? '', years_max: job.years_max ?? '',
    pay_min: job.pay.min || '', pay_max: job.pay.max || '', pay_period: job.pay.period, pay_currency: job.pay.currency, hide_pay: !!job.hide_pay,
    benefits: (job.benefits || []).join('\n'), requirements: (job.requirements || []).join('\n'),
    description: htmlToText(job.description),
    confidential: !!job.confidential, close_date: job.close_date || '', start_by: job.start_by || '', headcount: job.headcount,
  });
  const [error, setError] = useState('');
  const set = (patch: Partial<typeof f>) => setF({ ...f, ...patch });
  const save = async () => {
    setError('');
    try {
      const out = await api<{ job: Job }>(`/employer/jobs/${job.id}`, {
        ...f, benefits: f.benefits.split('\n'), requirements: f.requirements.split('\n'),
        years_min: f.years_min === '' ? 0 : +f.years_min, years_max: f.years_max === '' ? 0 : +f.years_max,
        pay_min: +f.pay_min || 0, pay_max: +f.pay_max || 0, description: textToHtml(f.description),
      }, 'PUT');
      onSaved(out.job);
    } catch (e: any) {
      setError(e.message);
    }
  };
  const sel = (key: keyof typeof f, options: { id: string | number; name: string }[], blank = true) => (
    <select value={String(f[key] ?? '')} onChange={(e) => set({ [key]: e.target.value } as Partial<typeof f>)}>
      {blank && <option value="">—</option>}
      {options.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
    </select>
  );
  return (
    <div className="card job-details-form">
      <h3>{t('job_details')}</h3>
      <label>{t('job_title')}<input value={f.title} maxLength={120} onChange={(e) => set({ title: e.target.value })} /></label>
      <div className="two-col">
        <div className="field-col"><span className="field-label">{t('pick_role')}</span>
          <SearchPicker name="role" title={t('pick_role')} options={titleOptions(catalog)} categories={catalog.categories}
            value={f.role_id ? [f.role_id] : []} onChange={(v) => {
              const r = catalog.roles.find((x) => String(x.id) === String(v[0]));
              set({ role_id: (v[0] as number) || '', ...(r?.category_id && !f.category_id ? { category_id: r.category_id } : {}) });
            }} /></div>
        <div className="field-col"><span className="field-label">{t('categories')}</span>
          <SearchPicker name="category" title={t('categories')} placeholder={t('search_categories')} options={catalog.categories}
            value={f.category_id ? [f.category_id] : []} onChange={(v) => set({ category_id: (v[0] as number) || '' })} /></div>
        <label>{t('area')}{sel('area_id', catalog.areas)}</label>
        <label>{t('workplace')}{sel('workplace', catalog.workplaces.map((k) => ({ id: k, name: label('wp_' + k) })), false)}</label>
        <label>{t('job_types')}{sel('availability', catalog.availability.map((k) => ({ id: k, name: label(k) })))}</label>
        <label>{t('career_level')}{sel('career_level', catalog.career_levels.map((k) => ({ id: k, name: label('cl_' + k) })))}</label>
        <label>{t('education_min')}{sel('education_level', catalog.education_levels.map((k) => ({ id: k, name: label('edu_' + k) })))}</label>
        <label>{t('headcount')}<input type="number" min={1} value={f.headcount} onChange={(e) => set({ headcount: +e.target.value || 1 })} /></label>
        <label>{t('years_experience')} ({t('from')})<input type="number" min={0} value={f.years_min} onChange={(e) => set({ years_min: e.target.value })} /></label>
        <label>{t('years_experience')} ({t('to')})<input type="number" min={0} value={f.years_max} onChange={(e) => set({ years_max: e.target.value })} /></label>
        <label>{t('pay')} ({t('from')})<input type="number" min={0} value={f.pay_min} onChange={(e) => set({ pay_min: e.target.value })} /></label>
        <label>{t('pay')} ({t('to')})<input type="number" min={0} value={f.pay_max} onChange={(e) => set({ pay_max: e.target.value })} /></label>
        <label>{t('currency')}{sel('pay_currency', [...new Set([job.pay.currency, 'EGP', 'AED', 'SAR', 'USD', 'EUR'])].filter(Boolean).map((c) => ({ id: c, name: c })), false)}</label>
        <label>{t('close_date')}<input type="date" value={f.close_date} onChange={(e) => set({ close_date: e.target.value })} /></label>
        <label>{t('start_date')}<input type="date" value={f.start_by} onChange={(e) => set({ start_by: e.target.value })} /></label>
      </div>
      <label className="check"><input type="checkbox" checked={f.hide_pay} onChange={(e) => set({ hide_pay: e.target.checked })} /> {t('hide_pay_job')}</label>
      <label className="check"><input type="checkbox" checked={f.confidential} onChange={(e) => set({ confidential: e.target.checked })} /> {t('confidential_job')}</label>
      <label>{t('about_job')}<textarea rows={8} dir="auto" value={f.description} onChange={(e) => set({ description: e.target.value })} /></label>
      <label>{t('requirements')} <span className="muted small">{t('one_per_line')}</span><textarea rows={3} value={f.requirements} onChange={(e) => set({ requirements: e.target.value })} /></label>
      <label>{t('benefits')} <span className="muted small">{t('one_per_line')}</span><textarea rows={3} value={f.benefits} placeholder={t('benefits_ph')} onChange={(e) => set({ benefits: e.target.value })} /></label>
      {error && <p className="error">{error}</p>}
      <div className="row">
        <button className="btn primary" onClick={save}>{t('save')}</button>
        <button className="btn ghost" onClick={onCancel}>{t('cancel')}</button>
      </div>
    </div>
  );
}

/** A short video from the hiring manager about the job and the place (shown on the job page). */
export function JobVideoCard({ job, onChange }: { job: Job; onChange: (j: Job) => void }) {
  const { t, lang } = useI18n();
  const toast = useToast();
  const [rec, setRec] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const onAccept = async (take: Take) => {
    setRec(false);
    setProgress(0);
    try {
      const out = await api<{ video: Video; upload: UploadInstructions }>(`/employer/jobs/${job.id}/video`, { mime_type: take.mimeType, language_code: lang });
      await uploadVideo(out.upload, take.blob, setProgress);
      const done = await api<{ job: Job }>(`/employer/jobs/${job.id}/video/${out.video.id}/complete`, { duration: take.duration });
      onChange(done.job);
      toast(t('job_video_saved'));
    } catch (e: any) {
      toast(e.message, 'bad');
    } finally {
      setProgress(null);
    }
  };
  return (
    <div className="card">
      <h3><VideoIcon size={17} className="ico" /> {t('job_video')}</h3>
      <p className="muted small">{t('job_video_sub')}</p>
      {progress !== null ? (
        <div className="progress"><div style={{ width: `${progress}%` }} /></div>
      ) : job.job_video ? (
        <>
          <VideoPlayer videoId={job.job_video.id} src={job.job_video.play_url} poster={job.job_video.thumb_url} vtt={job.job_video.captions_vtt} />
          <div className="row">
            <button className="btn ghost" onClick={() => setRec(true)}>↺ {t('retake')}</button>
            <button className="btn ghost danger" onClick={async () => onChange((await api<{ job: Job }>(`/employer/jobs/${job.id}/video/delete`, {})).job)}><Trash2 size={15} /> {t('delete')}</button>
          </div>
        </>
      ) : (
        <button className="btn soft" onClick={() => setRec(true)}><VideoIcon size={15} /> {t('record_job_video')}</button>
      )}
      {rec && <Recorder mode="reply" question={t('job_video_prompt')} maxSeconds={60} thinkSeconds={10} label={job.title} onAccept={onAccept} onClose={() => setRec(false)} />}
    </div>
  );
}

/** Shown while the company is not verified yet: the job goes live once JabJob checks the papers. */
export function PendingBanner({ check }: { check?: Job['company_check'] }) {
  const { t } = useI18n();
  const sent = check === 'pending';
  return (
    <div className="card warn-card">
      <strong>{t(sent ? 'job_pending_title' : 'job_papers_title')}</strong>
      <p className="small">{t(sent ? 'job_pending_text' : check === 'rejected' ? 'job_papers_again' : 'job_papers_text')}</p>
      {!sent && <Link className="btn primary small-btn" to="/employer/company#verify">{t('verify_company')}</Link>}
    </div>
  );
}
