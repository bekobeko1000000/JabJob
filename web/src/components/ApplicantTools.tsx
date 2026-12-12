import { useState } from 'react';
import { Plus, Star, Tag as TagIcon } from 'lucide-react';
import { api, type EmployerApplicant, type Label as JLabel, type Scorecard } from '../api';
import { PartyPopper } from 'lucide-react';
import { useAuth } from '../auth';
import { label, useI18n, type Key } from '../i18n';
import { Sheet } from './Filters';

export const REASONS = ['position_filled', 'experience', 'language', 'location', 'availability', 'pay', 'communication', 'no_answer', 'other'];
export const reasonText = (r: string | null | undefined) => (r ? label('why_' + r) : '');

function Stars({ value, onChange, size = 20 }: { value: number; onChange?: (n: number) => void; size?: number }) {
  return (
    <span className="stars">
      {[1, 2, 3, 4, 5].map((n) => (
        <button key={n} type="button" className={n <= value ? 'on' : ''} disabled={!onChange} style={{ fontSize: size }}
          onClick={() => onChange?.(n === value ? 0 : n)}>★</button>
      ))}
    </span>
  );
}

/** "★ 4.2 · 3 scores" pill. */
export function ScorePill({ app }: { app: EmployerApplicant }) {
  const { t } = useI18n();
  const s = app.score_summary;
  if (!s || !s.count) return null;
  return <span className="stars-mini"><Star size={13} fill="currentColor" /> {s.average} · {t('n_scores').replace('{n}', String(s.count))}</span>;
}

/** Each team member's scorecard on a candidate, and my own (editable). */
export function ScorecardPanel({ app, onUpdate }: { app: EmployerApplicant; onUpdate: (a: EmployerApplicant) => void }) {
  const { t } = useI18n();
  const { me } = useAuth();
  const mine = (app.scorecards || []).find((s) => s.user_id === me?.id);
  const [open, setOpen] = useState(false);
  const [f, setF] = useState<Partial<Scorecard>>(mine || { overall: 0, communication: null, skills: null, fit: null, recommend: null, note: '' });
  const [error, setError] = useState('');
  const save = async () => {
    setError('');
    try {
      const out = await api<{ applicant: EmployerApplicant }>(`/employer/applicants/${app.id}/scorecard`, f);
      onUpdate(out.applicant);
      setOpen(false);
    } catch (e: any) {
      setError(e.message);
    }
  };
  const others = (app.scorecards || []).filter((s) => s.user_id !== me?.id);
  const s = app.score_summary;
  return (
    <div className="scorecard">
      <div className="row between">
        <span className="small"><b>{t('team_score')}</b> {s?.count ? <>★ {s.average} · {t('rec_yes')} {s.hire} · {t('rec_maybe')} {s.maybe} · {t('rec_no')} {s.no}</> : <span className="muted">{t('no_scores')}</span>}</span>
        <button type="button" className="btn tiny soft" onClick={() => setOpen(!open)}>{mine ? t('edit_my_score') : t('score_candidate')}</button>
      </div>
      {open && (
        <div className="scorecard-form">
          {(['overall', 'communication', 'skills', 'fit'] as const).map((k) => (
            <div key={k} className="row between"><span className="small">{t(('sc_' + k) as Key)}</span>
              <Stars value={(f[k] as number) || 0} onChange={(n) => setF({ ...f, [k]: n })} /></div>
          ))}
          <div className="chips">
            {(['yes', 'maybe', 'no'] as const).map((r) => (
              <button key={r} type="button" className={'chip' + (f.recommend === r ? ' on' : '')} onClick={() => setF({ ...f, recommend: f.recommend === r ? null : r })}>{t(('rec_' + r) as Key)}</button>
            ))}
          </div>
          <textarea rows={2} placeholder={t('private_note')} value={f.note || ''} onChange={(e) => setF({ ...f, note: e.target.value })} />
          {error && <p className="error small">{error}</p>}
          <button type="button" className="btn primary small-btn" disabled={!f.overall} onClick={save}>{t('save')}</button>
        </div>
      )}
      {others.length > 0 && (
        <ul className="score-list small">
          {others.map((o) => (
            <li key={o.id}><b>{o.user}</b> ★ {o.overall}{o.recommend ? ' · ' + t(('rec_' + o.recommend) as Key) : ''}{o.note ? ` · “${o.note}”` : ''}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** Company labels ("Arabic native", "Call back"), tapped on and off per candidate. */
export function LabelPicker({ app, labels, onLabels, onUpdate }: {
  app: EmployerApplicant; labels: JLabel[]; onLabels: (l: JLabel[]) => void; onUpdate: (a: EmployerApplicant) => void;
}) {
  const { t } = useI18n();
  const [adding, setAdding] = useState(false);
  const [name, setName] = useState('');
  const on = (app.labels || []).map((l) => l.id);
  const setIds = async (ids: number[]) => {
    const out = await api<{ applicant: EmployerApplicant }>(`/employer/applicants/${app.id}/labels`, { label_ids: ids });
    onUpdate(out.applicant);
  };
  const create = async () => {
    if (!name.trim()) return;
    const out = await api<{ label: JLabel }>('/employer/labels', { name: name.trim(), color: labels.length });
    onLabels([...labels.filter((l) => l.id !== out.label.id), out.label]);
    await setIds([...on, out.label.id]);
    setName('');
    setAdding(false);
  };
  return (
    <div className="label-picker chips">
      <TagIcon size={14} className="muted" />
      {labels.map((l) => (
        <button key={l.id} type="button" className={'chip label-chip c' + (l.color % 6) + (on.includes(l.id) ? ' on' : '')}
          onClick={() => setIds(on.includes(l.id) ? on.filter((x) => x !== l.id) : [...on, l.id])}>{l.name}</button>
      ))}
      {adding ? (
        <input className="label-input" autoFocus value={name} maxLength={30} placeholder={t('new_label')}
          onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && create()} onBlur={() => (name ? create() : setAdding(false))} />
      ) : (
        <button type="button" className="chip" onClick={() => setAdding(true)}><Plus size={12} /> {t('label')}</button>
      )}
    </div>
  );
}

/** Pick why a candidate was not selected (the candidate sees a kind version). */
export function ReasonSheet({ open, name, onPick, onClose }: { open: boolean; name: string; onPick: (r: string) => void; onClose: () => void }) {
  const { t } = useI18n();
  const [r, setR] = useState('');
  return (
    <Sheet open={open} footer={false} title={t('why_not_selected').replace('{name}', name)} onClose={onClose}>
      <p className="muted small">{t('why_note')}</p>
      <div className="chips">
        {REASONS.map((k) => <button key={k} type="button" className={'chip' + (r === k ? ' on' : '')} onClick={() => setR(k)}>{reasonText(k)}</button>)}
      </div>
      <button className="btn primary block" disabled={!r} onClick={() => { onPick(r); setR(''); }}>{t('confirm_not_selected')}</button>
    </Sheet>
  );
}

/** Employer: send a job offer (pay, start date, place). The candidate accepts or declines in the app. */
export function OfferSheet({ app, open, defaults, onClose, onSent }: {
  app: EmployerApplicant | null; open: boolean; defaults?: { pay?: number | null; period?: string | null; place?: string | null };
  onClose: () => void; onSent: (a: EmployerApplicant) => void;
}) {
  const { t } = useI18n();
  const [pay, setPay] = useState<string>('');
  const [period, setPeriod] = useState('month');
  const [start, setStart] = useState('');
  const [place, setPlace] = useState('');
  const [note, setNote] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [seen, setSeen] = useState<number | null>(null);
  if (open && app && seen !== app.id) {
    setSeen(app.id);
    setPay(app.offer?.pay ? String(app.offer.pay) : defaults?.pay ? String(defaults.pay) : '');
    setPeriod(app.offer?.pay_period || defaults?.period || 'month');
    setStart(app.offer?.start_date || '');
    setPlace(app.offer?.place || defaults?.place || '');
    setNote(app.offer?.note || '');
    setError('');
  }
  const send = async () => {
    if (!app) return;
    setBusy(true);
    setError('');
    try {
      const out = await api<{ applicant: EmployerApplicant }>(`/employer/applicants/${app.id}/offer`,
        { pay: +pay || 0, pay_period: period, start_date: start || null, place, note });
      onSent(out.applicant);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Sheet open={open} footer={false} title={t('offer_to').replace('{name}', app?.candidate?.name || '')} onClose={onClose}>
      <p className="muted small">{t('offer_intro')}</p>
      <div className="row gap-s">
        <label className="grow">{t('offer_pay')}<input type="number" min={0} inputMode="numeric" value={pay} onChange={(e) => setPay(e.target.value)} /></label>
        <label>{t('offer_period')}
          <select value={period} onChange={(e) => setPeriod(e.target.value)}>
            {['month', 'day', 'event'].map((p) => <option key={p} value={p}>{label(p)}</option>)}
          </select>
        </label>
      </div>
      <label>{t('offer_start')}<input type="date" value={start} onChange={(e) => setStart(e.target.value)} /></label>
      <label>{t('offer_place')}<input value={place} maxLength={200} onChange={(e) => setPlace(e.target.value)} /></label>
      <label>{t('offer_note')}<textarea rows={3} value={note} maxLength={2000} onChange={(e) => setNote(e.target.value)} /></label>
      {error && <p className="error small">{error}</p>}
      <button className="btn primary block" disabled={busy} onClick={send}><PartyPopper size={16} /> {t('offer_send')}</button>
    </Sheet>
  );
}
