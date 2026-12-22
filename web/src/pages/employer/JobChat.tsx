import ErrorNote from '../../components/ErrorNote';
import { useEffect, useRef, useState } from 'react';
import { Check } from 'lucide-react';
import { useNavigate, useParams, Link } from 'react-router-dom';
import { api, track, type Job } from '../../api';
import { useI18n, tr } from '../../i18n';
import JobCardView from './JobCard';

// Screen E1: the employer describes the job in plain words; the assistant
// asks 2 or 3 follow-up questions and builds the job card.
export default function JobChat() {
  const { id } = useParams();
  const nav = useNavigate();
  const { t } = useI18n();
  const [job, setJob] = useState<Job | null>(null);
  const [chat, setChat] = useState<{ author: string; body: string }[]>([]);
  const [ready, setReady] = useState(false);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (id) api<{ job: Job }>(`/employer/jobs/${id}`).then((o) => {
      setJob(o.job);
      setChat(o.job.chat || []);
      setReady(!!(o.job.role || o.job.category));
    });
  }, [id]);
  useEffect(() => {
    // Mid-screen: the last reply stays in view between the top bar and the message box
    if (chat.length) endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }, [chat]);

  const send = async () => {
    const message = text.trim();
    if (!message) return;
    if (chat.length === 0) track('job_chat_start');
    setBusy(true);
    setError('');
    setChat((c) => [...c, { author: 'employer', body: message }]);
    setText('');
    try {
      const out = await api<{ job: Job; reply: string; ready: boolean }>('/employer/jobs/chat', { job_id: job?.id, message });
      setJob(out.job);
      setChat(out.job.chat || []);
      setReady(out.ready);
      if (!id) nav(`/employer/jobs/${out.job.id}/chat`, { replace: true });
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const publish = async () => {
    if (!job) return;
    try {
      await api(`/employer/jobs/${job.id}/publish`, {});
      nav(`/employer/jobs/${job.id}`);
      return;
    } catch (e: any) {
      setError(e.message);
    }
  };

  const canPublish = !!job && ready && job.state === 'draft';
  return (
    <div className="page chat-page">
      <div className="chat">
        <h2>{t('describe_job')}</h2>
        <div className="messages">
          {chat.length === 0 && (
            <div className="msg assistant">Hi! Tell me who you need, where, and when. For example: "{t('chat_placeholder').replace('e.g. ', '')}".</div>
          )}
          {chat.map((m, i) => <div key={i} className={'msg ' + m.author}>{m.body}</div>)}
          {busy && <div className="msg assistant typing">…</div>}
          <div ref={endRef} />
        </div>
        <form className="composer" onSubmit={(e) => (e.preventDefault(), send())}>
          <textarea
            rows={2} value={text} dir="auto" placeholder={t('chat_placeholder')}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }}
          />
          <button className="btn primary" disabled={busy || !text.trim()}>{t('send')}</button>
        </form>
        {!canPublish && <ErrorNote error={error} />}
      </div>
      <aside>
        {job ? <JobCardView job={job} /> : <div className="card muted">{tr('card_appears')}</div>}
        {canPublish && (
          <>
            {/* next to the button, so a refusal is seen without scrolling back up */}
            <ErrorNote error={error} />
            {/verif/i.test(error) && <Link className="btn block" to="/employer/company#verify">{t('verify_company')}</Link>}
            <button className="btn primary block big" onClick={publish}><Check size={18} /> {t('publish_job')}</button>
          </>
        )}
        {job && job.state !== 'draft' && (
          <button className="btn block" onClick={() => nav(`/employer/jobs/${job.id}`)}>{tr('back_to_job')}</button>
        )}
      </aside>
    </div>
  );
}
