import { Flag } from 'lucide-react';
import { useState } from 'react';
import { api } from '../api';
import { tr, type Key } from '../i18n';

const REASONS: [string, Key][] = [
  ['inappropriate', 'rep_inappropriate'],
  ['offensive', 'rep_offensive'],
  ['fake', 'rep_fake'],
  ['spam', 'rep_spam'],
  ['personal_data', 'rep_personal_data'],
  ['other', 'rep_other'],
];

/** "Report" link under a video or a job: sends it to JabJob's moderation queue. */
export default function ReportButton({ videoId, jobToken, chatId, onDone, startOpen }: {
  videoId?: number; jobToken?: string;
  /** A conversation (application id): reports the other side and blocks the chat. */
  chatId?: number; onDone?: (out: unknown) => void; startOpen?: boolean;
}) {
  const [open, setOpen] = useState(!!startOpen);
  const [reason, setReason] = useState('');
  const [note, setNote] = useState('');
  const [state, setState] = useState<'idle' | 'busy' | 'done' | 'error'>('idle');
  if (state === 'done') return <p className="muted small report-done">{tr('rep_thanks')}</p>;
  if (!open) {
    return (
      <button type="button" className="link small report-link" onClick={(e) => { e.stopPropagation(); setOpen(true); }}>
        <Flag size={15} className="ico" /> {tr('rep_report')}
      </button>
    );
  }
  const send = async () => {
    setState('busy');
    try {
      const out = chatId
        ? await api(`/chats/${chatId}/report`, { reason, note })
        : await api('/report', { video_id: videoId, job_token: jobToken, reason, note });
      setState('done');
      onDone?.(out);
    } catch {
      setState('error');
    }
  };
  return (
    <div className="report-box" onClick={(e) => e.stopPropagation()} onPointerDown={(e) => e.stopPropagation()}>
      <div className="small"><b>{tr('rep_why')}</b></div>
      <select value={reason} onChange={(e) => setReason(e.target.value)} aria-label={tr('rep_why')}>
        <option value="">—</option>
        {REASONS.map(([k, label]) => <option key={k} value={k}>{tr(label)}</option>)}
      </select>
      <textarea rows={2} maxLength={1000} placeholder={tr('rep_note')} value={note} onChange={(e) => setNote(e.target.value)} />
      {state === 'error' && <p className="error small">{tr('try_again')}</p>}
      <div className="row">
        <button type="button" className="btn ghost" onClick={() => setOpen(false)}>{tr('cancel')}</button>
        <button type="button" className="btn danger" disabled={!reason || state === 'busy'} onClick={send}>{tr('rep_send')}</button>
      </div>
    </div>
  );
}
