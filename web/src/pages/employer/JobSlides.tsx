import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { ArrowLeft, ArrowRight, Check, ChevronRight, Loader2, Plus, Sparkles, Trash2, Undo2 } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, track, type Job } from '../../api';
import { useAuth } from '../../auth';
import Dictate from '../../components/Dictate';
import ErrorNote from '../../components/ErrorNote';
import { PageSkeleton, useToast } from '../../components/ui';
import { label, useI18n } from '../../i18n';
import { htmlToText, textToHtml } from '../../text';

const MAX_QUESTIONS = 5;
const DICTATE = { url: '/employer/dictate', anyLanguage: true };

type Question = { key: number; text: string };
type Form = {
  title: string; headcount: number; area_id: number | ''; workplace: string; availability: string;
  pay_min: number | ''; pay_max: number | ''; pay_period: string; pay_currency: string;
  description: string; requirements: string; benefits: string; questions: Question[];
};

let lastKey = 0;
const question = (text: string): Question => ({ key: ++lastKey, text });

const formOf = (job: Job): Form => ({
  title: job.title === 'New job' ? '' : job.title, headcount: job.headcount || 1,
  area_id: job.area?.id || '', workplace: job.workplace || 'onsite', availability: job.availability || '',
  pay_min: job.pay.min || '', pay_max: job.pay.max || '', pay_period: job.pay.period, pay_currency: job.pay.currency,
  description: htmlToText(job.description),
  requirements: (job.requirements || []).join('\n'), benefits: (job.benefits || []).join('\n'),
  questions: (job.questions || []).map((q) => question(q.text)),
});

/** What the server gets. A job always keeps a title and one question, so empty ones are left out. */
const bodyOf = (f: Form) => {
  const { title, questions, ...rest } = f;
  const texts = questions.map((q) => q.text.trim()).filter(Boolean);
  return {
    ...rest, ...(title.trim() ? { title: title.trim() } : {}), ...(texts.length ? { questions: texts } : {}),
    pay_min: +f.pay_min || 0, pay_max: +f.pay_max || 0, description: textToHtml(f.description),
    requirements: f.requirements.split('\n'), benefits: f.benefits.split('\n'),
  };
};

// Screen E1: the employer says or pastes the job, and gets it back as slides to check and change.
export default function JobSlides() {
  const { id } = useParams();
  return id ? <Slides key={id} id={id} /> : <Start />;
}

function Start() {
  const { t, lang } = useI18n();
  const nav = useNavigate();
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const make = async () => {
    setBusy(true);
    setError('');
    track('job_chat_start');
    try {
      const out = await api<{ job: Job }>('/employer/jobs/chat', { message: text.trim() });
      nav(`/employer/jobs/${out.job.id}/chat`, { replace: true });
    } catch (e: any) {
      setError(e.message);
      setBusy(false);
    }
  };
  return (
    <div className="page slides-page start">
      <h1 className="page-title">{t('js_start_title')}</h1>
      <p className="muted slides-sub">{t('js_start_sub')}</p>
      <textarea className="slide-text" dir="auto" maxLength={8000} value={text} disabled={busy} placeholder={t('js_start_ph')} aria-label={t('js_start_title')}
        onChange={(e) => setText(e.target.value)} />
      {!busy && <Dictate {...DICTATE} lang={lang} buttonText={t('js_talk')} onText={(said) => setText((x) => (x.trim() ? x.trim() + '\n' : '') + said)} />}
      <ErrorNote error={error} />
      <button className="btn primary block big" disabled={busy || !text.trim()} onClick={make}>
        {busy ? <><Loader2 size={18} className="spin" /> {t('js_making')}</> : <><Sparkles size={18} /> {t('js_make')}</>}
      </button>
    </div>
  );
}

function Slides({ id }: { id: string }) {
  const { t } = useI18n();
  const { catalog } = useAuth();
  const nav = useNavigate();
  const toast = useToast();
  const [job, setJob] = useState<Job | null>(null);
  const [f, setF] = useState<Form | null>(null);
  const [at, setAt] = useState(0);
  const [saved, setSaved] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const trackRef = useRef<HTMLDivElement>(null);
  const touching = useRef(false);
  const resting = useRef(0);
  const queue = useRef<Promise<unknown>>(Promise.resolve());

  const show = (j: Job) => {
    const form = formOf(j);
    setJob(j);
    setF(form);
    setSaved(JSON.stringify(bodyOf(form)));
  };
  useEffect(() => {
    api<{ job: Job }>(`/employer/jobs/${id}`).then((o) => show(o.job)).catch((e) => setError(e.message));
  }, [id]);

  const draft = job?.state === 'draft';
  const current = f ? JSON.stringify(bodyOf(f)) : '';
  const dirty = !!f && current !== saved;

  // One save at a time, so an older text never lands after a newer one
  const save = (text: string) => {
    const run = queue.current.then(async () => {
      await api(`/employer/jobs/${id}`, JSON.parse(text), 'PUT');
      setSaved(text);
      setError('');
    });
    queue.current = run.catch(() => undefined);
    return run;
  };
  // A draft saves itself; a job people can already see waits for "Save changes"
  const pending = useRef('');
  pending.current = draft && dirty ? current : '';
  useEffect(() => {
    if (!pending.current) return;
    const timer = window.setTimeout(() => save(pending.current).catch((e) => setError(e.message)), 700);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [current, draft]);
  useEffect(() => () => {
    if (pending.current) save(pending.current).catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Adding or deleting a slide: browsers keep the old neighbour in view, so go to the slide that belongs here
  const land = useRef<number | null>(null);
  const count = f?.questions.length;
  useLayoutEffect(() => {
    const el = trackRef.current;
    const slide = land.current === null ? null : (el?.children[land.current] as HTMLElement | undefined);
    land.current = null;
    if (el && slide) el.scrollTo({ left: slide.offsetLeft, behavior: 'instant' });
  }, [count]);

  if (!job || !f || !catalog) return error ? <ErrorNote error={error} /> : <PageSkeleton />;

  const set = (patch: Partial<Form>) => setF((x) => x && { ...x, ...patch });
  const setQuestion = (key: number, text: string) =>
    setF((x) => x && { ...x, questions: x.questions.map((q) => (q.key === key ? { ...q, text } : q)) });
  const go = (i: number) => {
    const el = trackRef.current;
    const slide = el?.children[i] as HTMLElement | undefined;
    if (el && slide) el.scrollTo({ left: slide.offsetLeft, behavior: 'smooth' });
  };

  const nearest = () => Math.round(Math.abs(trackRef.current!.scrollLeft) / Math.max(1, trackRef.current!.clientWidth));
  // Tapping a box or a button while the slides still move can stop them a little off: finish the move
  const settle = () => {
    window.clearTimeout(resting.current);
    resting.current = window.setTimeout(() => {
      if (trackRef.current && !touching.current) go(nearest());
    }, 160);
  };

  const write = async (part: 'description' | 'question', data: { text?: string; note?: string; others?: string[] }) =>
    (await api<{ text: string }>(`/employer/jobs/${id}/write`, { part, ...data })).text;
  const others = (key?: number) => f.questions.filter((q) => q.key !== key).map((q) => q.text);

  const changeJob = async (message: string) => {
    if (dirty) await save(current);
    show((await api<{ job: Job }>('/employer/jobs/chat', { job_id: job.id, message })).job);
  };
  const finish = async () => {
    setBusy(true);
    setError('');
    try {
      if (dirty) await save(current);
      if (draft) await api(`/employer/jobs/${id}/publish`, {});
      else toast(t('saved'));
      nav(`/employer/jobs/${id}`, { replace: true });
    } catch (e: any) {
      setError(e.message);
      setBusy(false);
    }
  };

  const options = (list: { id: string | number; name: string }[]) => list.map((o) => <option key={o.id} value={o.id}>{o.name}</option>);
  const num = (v: string) => (v === '' ? '' : Math.max(0, +v));
  const asked = f.questions.filter((q) => q.text.trim());
  const pay = [f.pay_min, f.pay_max].filter(Boolean).map((n) => Number(n).toLocaleString('en')).join('–');
  const area = catalog.areas.find((a) => a.id === f.area_id)?.name;

  const slides: { key: string; name: string; sum: string; body: ReactNode }[] = [
    {
      key: 'job', name: t('js_job'),
      sum: [f.title, area, pay && `\u2066${pay}\u2069 ${label('cur_' + f.pay_currency)}`].filter(Boolean).join(' · '),
      body: (
        <>
          <label>{t('job_title')}<input value={f.title} dir="auto" maxLength={120} onChange={(e) => set({ title: e.target.value })} /></label>
          <div className="slide-fields">
            <label>{t('area')}<select value={f.area_id} onChange={(e) => set({ area_id: +e.target.value || '' })}><option value="">—</option>{options(catalog.areas)}</select></label>
            <label>{t('headcount')}<input type="number" inputMode="numeric" min={1} value={f.headcount || ''} onChange={(e) => set({ headcount: +e.target.value })} /></label>
            <label>{t('job_types')}<select value={f.availability} onChange={(e) => set({ availability: e.target.value })}><option value="">—</option>{options(catalog.availability.map((k) => ({ id: k, name: label(k) })))}</select></label>
            <label>{t('workplace')}<select value={f.workplace} onChange={(e) => set({ workplace: e.target.value })}>{options(catalog.workplaces.map((k) => ({ id: k, name: label('wp_' + k) })))}</select></label>
            <label>{t('pay')} ({t('from')})<input type="number" inputMode="numeric" min={0} value={f.pay_min} onChange={(e) => set({ pay_min: num(e.target.value) })} /></label>
            <label>{t('pay')} ({t('to')})<input type="number" inputMode="numeric" min={0} value={f.pay_max} onChange={(e) => set({ pay_max: num(e.target.value) })} /></label>
            <label>{t('currency')}<select value={f.pay_currency} onChange={(e) => set({ pay_currency: e.target.value })}>{options([...new Set([f.pay_currency, 'EGP', 'AED', 'SAR', 'USD', 'EUR'])].filter(Boolean).map((c) => ({ id: c, name: c })))}</select></label>
            <label>{t('js_pay_per')}<select value={f.pay_period} onChange={(e) => set({ pay_period: e.target.value })}>{options(['month', 'day', 'event'].map((k) => ({ id: k, name: label(k) })))}</select></label>
          </div>
          {draft && <Change placeholder={t('js_change_job_ph')} run={changeJob} />}
        </>
      ),
    },
    {
      key: 'jd', name: t('js_jd'), sum: f.description,
      body: (
        <>
          <textarea className="slide-text" dir="auto" maxLength={4000} aria-label={t('js_jd')} value={f.description} onChange={(e) => set({ description: e.target.value })} />
          <Change placeholder={t('js_change_jd_ph')} value={f.description} restore={(description) => set({ description })}
            run={async (note) => set({ description: await write('description', { text: f.description, note }) })} />
        </>
      ),
    },
    {
      key: 'needs', name: t('js_needs'), sum: [f.requirements, f.benefits].filter((x) => x.trim()).join('\n').split('\n').filter(Boolean).join(' · '),
      body: (
        <>
          <label className="grow">{t('requirements')} <span className="muted small">{t('one_per_line')}</span>
            <textarea className="slide-text" dir="auto" value={f.requirements} onChange={(e) => set({ requirements: e.target.value })} /></label>
          <label className="grow">{t('benefits')} <span className="muted small">{t('one_per_line')}</span>
            <textarea className="slide-text" dir="auto" placeholder={t('benefits_ph')} value={f.benefits} onChange={(e) => set({ benefits: e.target.value })} /></label>
        </>
      ),
    },
    ...f.questions.map((q, i) => ({
      key: 'q' + q.key, name: t('js_question_n').replace('{n}', String(i + 1)), sum: q.text,
      body: (
        <>
          <textarea className="slide-text ask" dir="auto" maxLength={500} aria-label={t('js_question_n').replace('{n}', String(i + 1))} value={q.text} onChange={(e) => setQuestion(q.key, e.target.value)} />
          <p className="muted small slide-note">{t('js_q_help')}</p>
          <Change placeholder={t('js_change_q_ph')} value={q.text} restore={(text) => setQuestion(q.key, text)}
            run={async (note) => setQuestion(q.key, await write('question', { text: q.text, note, others: others(q.key) }))} />
        </>
      ),
    })),
    ...(f.questions.length < MAX_QUESTIONS ? [{
      key: 'new', name: t('js_new_question'), sum: '',
      body: <NewQuestion write={(note) => write('question', { note, others: others() })}
        add={(text) => { land.current = at; setF((x) => x && { ...x, questions: [...x.questions, question(text)] }); }} />,
    }] : []),
  ];
  const total = slides.length + 1;
  const here = Math.min(at, total - 1);
  const last = here === total - 1;
  const newAt = slides.findIndex((s) => s.key === 'new');
  const problem = !f.title.trim() ? t('js_need_title') : !asked.length ? t('js_need_question') : '';
  const heading = last ? t(draft ? 'js_check' : 'js_check_live') : slides[here].name;
  const removable = f.questions.find((q) => slides[here]?.key === 'q' + q.key);

  return (
    <div className="page slides-page">
      <div className="slide-dots">
        {Array.from({ length: total }, (_, i) => (
          <button key={i} type="button" className={i === here ? 'now' : i < here ? 'done' : ''} aria-label={slides[i]?.name || t('js_check')}
            aria-current={i === here ? 'step' : undefined} onClick={() => go(i)}><i /></button>
        ))}
      </div>
      <div className="slide-head">
        <h1>{heading}</h1>
        {draft && <span className="muted small" role="status">{dirty ? t('js_saving') : t('saved')}</span>}
        {removable && (
          <button type="button" className="icon-btn" aria-label={t('delete')} title={t('delete')}
            onClick={() => { land.current = here; set({ questions: f.questions.filter((q) => q !== removable) }); }}><Trash2 size={19} /></button>
        )}
        <b className="slide-count" dir="ltr">{here + 1}/{total}</b>
      </div>
      <div className="slide-track" ref={trackRef}
        onTouchStart={() => { touching.current = true; }}
        onTouchEnd={() => { touching.current = false; settle(); }}
        onTouchCancel={() => { touching.current = false; settle(); }}
        onScroll={() => { setAt(nearest()); settle(); }}>
        {slides.map((s, i) => (
          <section key={s.key} className="slide" aria-label={s.name} inert={i !== here}><div className="card">{s.body}</div></section>
        ))}
        <section className="slide" aria-label={t('js_check')} inert={!last}>
          <div className="card slide-list">
            {slides.map((s, i) => s.key !== 'new' && (
              <button key={s.key} type="button" className="list-row" onClick={() => go(i)}>
                <span className="row-main"><span className="row-title">{s.name}</span>
                  <span className={'row-sub' + (s.sum.trim() ? '' : ' missing')} dir="auto">{s.sum.trim() || t('js_missing')}</span></span>
                <ChevronRight size={18} className="flip-rtl" />
              </button>
            ))}
            {newAt >= 0
              ? <button type="button" className="list-row" onClick={() => go(newAt)}><Plus size={18} /><span className="row-title">{t('js_add_slide')}</span></button>
              : <p className="muted small">{t('js_q_max')}</p>}
            <Link className="link" to={`/employer/jobs/${id}`}>{t('js_all_details')}</Link>
          </div>
        </section>
      </div>
      <ErrorNote error={error} />
      {last && problem && <p className="error small">{problem}</p>}
      {!draft && dirty && <p className="muted small slide-note">{t('js_live_note')}</p>}
      <div className="slide-nav">
        <button type="button" className="btn icon-only" disabled={!here} aria-label={t('back')} onClick={() => go(here - 1)}><ArrowLeft size={20} className="flip-rtl" /></button>
        {!draft && dirty && !last && <button type="button" className="btn" disabled={busy || !!problem} onClick={finish}>{t('js_save_live')}</button>}
        {last ? (
          <button type="button" className="btn primary" disabled={busy || !!problem || (!draft && !dirty)} onClick={finish}>
            {busy ? <Loader2 size={18} className="spin" /> : <Check size={18} />} {t(draft ? 'publish_job' : 'js_save_live')}
          </button>
        ) : (
          <button type="button" className="btn primary" onClick={() => go(here + 1)}>{t('next')} <ArrowRight size={18} className="flip-rtl" /></button>
        )}
      </div>
    </div>
  );
}

/** "Say what to change": typed or spoken, then the slide is rewritten. With `restore` it can be undone. */
function Change({ placeholder, run, value, restore }: {
  placeholder: string; run: (note: string) => Promise<void>; value?: string; restore?: (text: string) => void;
}) {
  const { t, lang } = useI18n();
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [before, setBefore] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const change = async () => {
    setBusy(true);
    setError('');
    setDone(false);
    try {
      await run(note.trim());
      setBefore(value ?? null);
      setDone(true);
      setNote('');
    } catch (e: any) {
      setError(e.code === 'ai_off' ? t('js_ai_off') : e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="slide-change" onSubmit={(e) => { e.preventDefault(); if (note.trim() && !busy) change(); }}>
      <div className="slide-change-row">
        <input value={note} dir="auto" disabled={busy} placeholder={placeholder} aria-label={t('js_change')} onChange={(e) => setNote(e.target.value)} />
        <Dictate {...DICTATE} compact lang={lang} buttonText={t('js_talk')} onText={(said) => setNote((x) => `${x} ${said}`.trim())} />
        {!!note.trim() && <button className="btn" disabled={busy}>{busy ? <><Loader2 size={18} className="spin" /> {t('js_working')}</> : <><Sparkles size={17} /> {t('js_change')}</>}</button>}
      </div>
      {error && <p className="error small">{error}</p>}
      {done && (
        <p className="muted small slide-changed" role="status">{t('js_changed')}
          {restore && before !== null && <button type="button" className="link" onClick={() => { restore(before); setDone(false); }}><Undo2 size={14} /> {t('undo')}</button>}
        </p>
      )}
    </form>
  );
}

/** The slide that makes a new question slide: say what you want to know, or let JabJob suggest. */
function NewQuestion({ write, add }: { write: (note: string) => Promise<string>; add: (text: string) => void }) {
  const { t, lang } = useI18n();
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const put = (text: string) => {
    add(text);
    setNote('');
  };
  const generate = async () => {
    setBusy(true);
    setError('');
    try {
      put(await write(note.trim()));
    } catch (e: any) {
      setError(e.code === 'ai_off' ? t('js_ai_off') : e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <textarea className="slide-text ask" dir="auto" maxLength={500} disabled={busy} placeholder={t('js_ask_ph')} aria-label={t('js_new_question')} value={note} onChange={(e) => setNote(e.target.value)} />
      <p className="muted small slide-note">{t('js_ask_help')}</p>
      {!busy && <Dictate {...DICTATE} lang={lang} buttonText={t('js_talk')} onText={(said) => setNote((x) => `${x} ${said}`.trim())} />}
      {error && <p className="error small">{error}</p>}
      <button type="button" className="btn primary block" disabled={busy} onClick={generate}>
        {busy ? <><Loader2 size={18} className="spin" /> {t('js_working')}</> : <><Sparkles size={18} /> {t(note.trim() ? 'js_write_q' : 'js_suggest_q')}</>}
      </button>
      {!!note.trim() && !busy && <button type="button" className="btn block ghost" onClick={() => put(note.trim())}>{t('js_own_words')}</button>}
    </>
  );
}
