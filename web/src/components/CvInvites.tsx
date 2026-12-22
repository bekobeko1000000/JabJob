import { useEffect, useRef, useState } from 'react';
import { FileUp, Send, X } from 'lucide-react';
import { api, API_ORIGIN, ApiError, type Job } from '../api';
import { useI18n, type Key } from '../i18n';
import ErrorNote from './ErrorNote';

type Status = 'draft' | 'queued' | 'failed' | 'sent' | 'opened' | 'started' | 'done' | 'stopped';
interface Invite { id: number; name: string; email: string; several: boolean; status: Status; date: string | null }
interface State { invites: Invite[]; email_ready: boolean }

const TONE: Record<Status, string> = { draft: '', queued: 'info', failed: 'bad', sent: '', opened: 'info', started: 'warn', done: 'good', stopped: 'muted' };
const MAX_MB = 10;

async function uploadCv(jobId: number, file: File) {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch(`${API_ORIGIN}/api/jabjob/employer/jobs/${jobId}/cv`, {
    method: 'POST', credentials: 'include', headers: { 'X-JabJob': '1' }, body: form,
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(data?.error?.message || `Request failed (${res.status})`, data?.error?.code || 'error', res.status);
  return data as { invite: Invite; already: boolean };
}

/** Upload one or many CVs: the server reads each name and email, the employer checks the list, and
 *  everyone gets an email with the job's screening link. The CV files are not kept. */
export default function CvInvites({ job }: { job: Job }) {
  const { t, lang } = useI18n();
  const path = `/employer/jobs/${job.id}/cv`;
  const [state, setState] = useState<State | null>(null);
  const [reading, setReading] = useState<{ n: number; of: number } | null>(null);
  const [notes, setNotes] = useState<string[]>([]);
  const [allowed, setAllowed] = useState(false);
  const [mailLang, setMailLang] = useState<string>(lang);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const input = useRef<HTMLInputElement>(null);
  const load = () => api<State>(path).then(setState).catch(() => {});
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job.id]);
  const sending = !!state?.invites.some((i) => i.status === 'queued');
  useEffect(() => {
    if (!sending) return;
    const id = setInterval(load, 4000);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sending]);

  if (!state || !job.questions?.length) return null;
  const drafts = state.invites.filter((i) => i.status === 'draft' || i.status === 'failed');
  const sent = state.invites.filter((i) => !drafts.includes(i));
  const ready = drafts.filter((i) => i.email);

  const errorText = (e: unknown) => {
    if (!(e instanceof ApiError)) return t('try_again');
    return e.code.startsWith('cv_') ? t(e.code as Key) : e.message;
  };
  const add = async (files: File[]) => {
    setError('');
    const problems: string[] = [];
    for (const [i, file] of files.entries()) {
      setReading({ n: i + 1, of: files.length });
      try {
        if (file.size > MAX_MB * 1024 * 1024) throw new ApiError('', 'cv_too_big', 413);
        const out = await uploadCv(job.id, file);
        if (out.already) problems.push(`${file.name}: ${t('cv_already')}`);
      } catch (e) {
        problems.push(`${file.name}: ${errorText(e)}`);
      }
    }
    setNotes(problems);
    setReading(null);
    await load();
  };
  const patch = (id: number, vals: Partial<Invite>) =>
    setState((s) => s && { ...s, invites: s.invites.map((i) => (i.id === id ? { ...i, ...vals } : i)) });
  const save = async (inv: Invite) => {
    setError('');
    try {
      const out = await api<{ invite: Invite }>(`${path}/${inv.id}`, { name: inv.name, email: inv.email }, 'PUT');
      patch(inv.id, out.invite);
      return true;
    } catch (e) {
      setError(`${inv.email}: ${errorText(e)}`);
      return false;
    }
  };
  const remove = async (id: number) => setState(await api<State>(`${path}/${id}/delete`, {}));
  const send = async () => {
    setBusy(true);
    setError('');
    try {
      setState(await api<State>(`${path}/send`, { ids: ready.map((i) => i.id), allowed, lang: mailLang }));
      setAllowed(false);
      setNotes([]);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card cv-invites">
      <h3><FileUp size={18} className="ico" /> {t('cv_title')}</h3>
      <p className="small muted">{t('cv_help')}</p>
      <input ref={input} type="file" multiple hidden accept=".pdf,.doc,.docx,.jpg,.jpeg,.png"
        onChange={(e) => { const files = [...(e.target.files || [])]; e.target.value = ''; if (files.length) add(files); }} />
      <button className="btn primary block" disabled={!!reading} onClick={() => input.current?.click()}>
        <FileUp size={15} /> {reading ? t('cv_reading').replace('{n}', String(reading.n)).replace('{of}', String(reading.of)) : t('cv_upload')}
      </button>
      {notes.map((n) => <p key={n} className="small cv-note"><bdi>{n}</bdi></p>)}
      {drafts.length > 0 && (
        <>
          <h4>{t('cv_check')}</h4>
          <ul className="cv-list">
            {drafts.map((i) => (
              <li key={i.id}>
                <div className="cv-fields">
                  <input value={i.name} placeholder={t('your_name')} aria-label={t('your_name')}
                    onChange={(e) => patch(i.id, { name: e.target.value })} onBlur={() => save(i)} />
                  <input type="email" dir="ltr" value={i.email} placeholder={t('cv_type_email')} aria-label={t('email')}
                    onChange={(e) => patch(i.id, { email: e.target.value })} onBlur={() => save(i)} />
                  {!i.email && <span className="small cv-note">{t('cv_no_email')}</span>}
                  {i.several && <span className="small cv-note">{t('cv_several')}</span>}
                  {i.status === 'failed' && <span className="small cv-note">{t('cv_s_failed')}</span>}
                </div>
                <button className="link danger" aria-label={t('cv_remove')} onClick={() => remove(i.id)}><X size={18} /></button>
              </li>
            ))}
          </ul>
          {state.email_ready ? (
            <>
              <label className="cv-lang">{t('cv_lang')}
                <select value={mailLang} onChange={(e) => setMailLang(e.target.value)}>
                  <option value="en">English</option>
                  <option value="ar">العربية</option>
                </select>
              </label>
              <label className="check">
                <input type="checkbox" checked={allowed} onChange={(e) => setAllowed(e.target.checked)} />
                <span>{t('cv_allowed')}</span>
              </label>
              <button className="btn primary block" disabled={busy || !allowed || !ready.length} onClick={send}>
                <Send size={15} /> {t('cv_send').replace('{n}', String(ready.length))}
              </button>
            </>
          ) : <p className="small cv-note">{t('cv_email_off')}</p>}
        </>
      )}
      {sent.length > 0 && (
        <>
          <h4>{t('cv_invited')}</h4>
          <ul className="cv-list">
            {sent.map((i) => (
              <li key={i.id}>
                <div className="cv-who"><strong>{i.name || i.email || '—'}</strong>{i.name && <bdi className="small muted" dir="ltr">{i.email}</bdi>}</div>
                <span className={`tag ${TONE[i.status]}`}>{t(`cv_s_${i.status}` as Key)}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      <ErrorNote error={error} />
    </div>
  );
}
