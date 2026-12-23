import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Briefcase, GraduationCap, Mic, Plus, Sparkles, Trash2, Video as VideoIcon, X } from 'lucide-react';
import { api, type Catalog, type Education, type Experience, type Level, type Profile } from '../api';
import { label, tr, useI18n } from '../i18n';
import { Chips } from './Chips';
import VideoPlayer from './VideoPlayer';
import SearchPicker from './SearchPicker';

type Set = (patch: Partial<Profile>) => void;

/** Job titles as removable tags, typed in freely (suggestions from the role templates). */
export function TitlesInput({ value, onChange, suggestions }: { value: string[]; onChange: (v: string[]) => void; suggestions: string[] }) {
  const [text, setText] = useState('');
  const add = (x: string) => {
    const v = x.trim();
    if (v && !value.some((t) => t.toLowerCase() === v.toLowerCase()) && value.length < 5) onChange([...value, v]);
    setText('');
  };
  return (
    <div className="titles-input">
      <div className="chips">
        {value.map((x) => (
          <span key={x} className="chip on">{x} <button type="button" className="chip-x" aria-label={tr('delete')} onClick={() => onChange(value.filter((v) => v !== x))}><X size={12} /></button></span>
        ))}
      </div>
      <input list="jj-titles" value={text} placeholder={tr('job_titles_ph')} onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ',') { e.preventDefault(); add(text); } }} onBlur={() => text && add(text)} />
      <datalist id="jj-titles">{suggestions.map((s) => <option key={s} value={s} />)}</datalist>
    </div>
  );
}

/** Career interests: what Wuzzuf asks, in taps. */
export function CareerSection({ p, set, catalog }: { p: Profile; set: Set; catalog: Catalog }) {
  const { t } = useI18n();
  return (
    <section id="career">
      <h4>{t('career_interests')}</h4>
      <label className="field-label">{t('job_status')}</label>
      <Chips multiple={false} options={catalog.job_statuses.map((k) => ({ id: k, name: label('js_' + k) }))}
        value={[p.job_status || 'active']} onChange={(v) => set({ job_status: (v[0] as Profile['job_status']) || 'active' })} />
      <label className="field-label">{t('career_level')}</label>
      <Chips multiple={false} options={catalog.career_levels.map((k) => ({ id: k, name: label('cl_' + k) }))}
        value={p.career_level ? [p.career_level] : []} onChange={(v) => set({ career_level: (v[0] as string) || null })} />
      <div className="two-col">
        <label>{t('years_experience')}
          <input type="number" min={0} max={60} value={p.years_experience ?? ''} onChange={(e) => set({ years_experience: e.target.value === '' ? null : +e.target.value })} />
        </label>
        <label>{t('education_level')}
          <select value={p.education_level || ''} onChange={(e) => set({ education_level: e.target.value || null })}>
            <option value="">—</option>
            {catalog.education_levels.map((k) => <option key={k} value={k}>{label('edu_' + k)}</option>)}
          </select>
        </label>
      </div>
      <label className="field-label">{t('job_titles')}</label>
      <TitlesInput value={p.job_titles || []} onChange={(v) => set({ job_titles: v })} suggestions={catalog.roles.map((r) => r.name)} />
      <label className="field-label">{t('categories')} <span className="muted small">{t('up_to_3')}</span></label>
      <SearchPicker multiple name="categories" title={t('categories')} placeholder={t('search_categories')} options={catalog.categories}
        value={p.category_ids || []} onChange={(v) => set({ category_ids: (v as number[]).slice(-3) })} />
      <label className="field-label">{t('job_types')}</label>
      <Chips options={catalog.availability.map((k) => ({ id: k, name: label(k) }))} value={p.job_types || []}
        onChange={(v) => set({ job_types: v as string[] })} />
      <label className="field-label">{t('workplace')}</label>
      <Chips multiple={false} options={[...catalog.workplaces, 'any'].map((k) => ({ id: k, name: label('wp_' + k) }))}
        value={[p.workplace || 'any']} onChange={(v) => set({ workplace: (v[0] as string) || 'any' })} />
    </section>
  );
}

const blankExp: Experience = { title: '', company: '', date_start: null, date_end: null, is_current: false, summary: '' };

/** Work history: one line per job, each can carry a short "what I did there" clip. */
export function ExperienceEditor({ items, onChange }: { items: Experience[]; onChange: (x: Experience[]) => void }) {
  const { t } = useI18n();
  const [edit, setEdit] = useState<number | null>(null);
  const [draft, setDraft] = useState<Experience>(blankExp);
  const open = (i: number | null) => { setEdit(i); setDraft(i === null || i < 0 ? blankExp : items[i]); };
  const commit = () => {
    if (!draft.title.trim()) return;
    const next = [...items];
    if (edit !== null && edit >= 0) next[edit] = draft; else next.push(draft);
    onChange(next);
    setEdit(null);
  };
  const month = (d: string | null) => (d ? d.slice(0, 7) : '');
  return (
    <section id="experience">
      <h4><Briefcase size={16} className="ico" /> {t('work_history')}</h4>
      <div className="list-card flat">
        {items.map((e, i) => (
          <div key={e.id ?? 'n' + i} className="list-row exp-row">
            <span className="row-main" onClick={() => open(i)}>
              <span className="row-title">{e.title}{e.company ? ` · ${e.company}` : ''}</span>
              <span className="row-sub">{month(e.date_start)}{e.date_start || e.is_current ? ' – ' : ''}{e.is_current ? t('present') : month(e.date_end)}{e.summary ? ` · ${e.summary}` : ''}</span>
            </span>
            {e.id && (e.video
              ? <span className="tag good"><VideoIcon size={12} /> {t('clip')}</span>
              : <Link className="btn tiny ghost" to={`/me/clip?type=experience&exp=${e.id}`}><Mic size={13} /> {t('add_clip')}</Link>)}
            <button className="icon-btn" aria-label={t('delete')} onClick={() => onChange(items.filter((_, j) => j !== i))}><Trash2 size={15} /></button>
          </div>
        ))}
        {items.length === 0 && edit === null && <p className="muted small pad">{t('work_history_empty')}</p>}
      </div>
      {edit === null ? (
        <button type="button" className="btn ghost small-btn" onClick={() => open(-1)}><Plus size={15} /> {t('add_job')}</button>
      ) : (
        <div className="card inline-form">
          <div className="two-col">
            <label>{t('job_title')}<input value={draft.title} onChange={(e) => setDraft({ ...draft, title: e.target.value })} /></label>
            <label>{t('company')}<input value={draft.company} onChange={(e) => setDraft({ ...draft, company: e.target.value })} /></label>
            <label>{t('from')}<input type="month" value={month(draft.date_start)} onChange={(e) => setDraft({ ...draft, date_start: e.target.value || null })} /></label>
            {!draft.is_current && <label>{t('to')}<input type="month" value={month(draft.date_end)} onChange={(e) => setDraft({ ...draft, date_end: e.target.value || null })} /></label>}
          </div>
          <label className="check"><input type="checkbox" checked={draft.is_current} onChange={(e) => setDraft({ ...draft, is_current: e.target.checked })} /> {t('i_work_here')}</label>
          <label>{t('one_line_summary')}<input maxLength={200} value={draft.summary} onChange={(e) => setDraft({ ...draft, summary: e.target.value })} /></label>
          <div className="row">
            <button type="button" className="btn ghost" onClick={() => setEdit(null)}>{t('cancel')}</button>
            <button type="button" className="btn primary" disabled={!draft.title.trim()} onClick={commit}>{t('done')}</button>
          </div>
        </div>
      )}
    </section>
  );
}

export function EducationEditor({ items, onChange, catalog }: { items: Education[]; onChange: (x: Education[]) => void; catalog: Catalog }) {
  const { t } = useI18n();
  const [draft, setDraft] = useState<Education | null>(null);
  return (
    <section id="education">
      <h4><GraduationCap size={16} className="ico" /> {t('education')}</h4>
      <div className="list-card flat">
        {items.map((e, i) => (
          <div key={e.id ?? 'n' + i} className="list-row">
            <span className="row-main">
              <span className="row-title">{label('edu_' + e.level)}{e.field ? ` · ${e.field}` : ''}</span>
              <span className="row-sub">{e.school}{e.year ? ` · ${e.year}` : ''}</span>
            </span>
            <button className="icon-btn" aria-label={t('delete')} onClick={() => onChange(items.filter((_, j) => j !== i))}><Trash2 size={15} /></button>
          </div>
        ))}
      </div>
      {!draft ? (
        <button type="button" className="btn ghost small-btn" onClick={() => setDraft({ level: 'bachelor', school: '', field: '', year: null })}><Plus size={15} /> {t('add_education')}</button>
      ) : (
        <div className="card inline-form">
          <div className="two-col">
            <label>{t('education_level')}
              <select value={draft.level} onChange={(e) => setDraft({ ...draft, level: e.target.value })}>
                {catalog.education_levels.map((k) => <option key={k} value={k}>{label('edu_' + k)}</option>)}
              </select>
            </label>
            <label>{t('school')}<input value={draft.school} onChange={(e) => setDraft({ ...draft, school: e.target.value })} /></label>
            <label>{t('field_of_study')}<input value={draft.field} onChange={(e) => setDraft({ ...draft, field: e.target.value })} /></label>
            <label>{t('grad_year')}<input type="number" min={1950} max={2035} value={draft.year ?? ''} onChange={(e) => setDraft({ ...draft, year: e.target.value ? +e.target.value : null })} /></label>
          </div>
          <div className="row">
            <button type="button" className="btn ghost" onClick={() => setDraft(null)}>{t('cancel')}</button>
            <button type="button" className="btn primary" onClick={() => { onChange([...items, draft]); setDraft(null); }}>{t('done')}</button>
          </div>
        </div>
      )}
    </section>
  );
}

export function PersonalSection({ p, set, catalog }: { p: Profile; set: Set; catalog: Catalog }) {
  const { t } = useI18n();
  return (
    <section id="personal">
      <h4>{t('personal_info')} <span className="muted small">{t('optional')}</span></h4>
      <div className="two-col">
        <label>{t('birth_year')}
          <input type="number" min={1940} max={2012} value={p.birth_year ?? ''} onChange={(e) => set({ birth_year: e.target.value ? +e.target.value : null })} />
        </label>
        <label>{t('nationality')}
          <select value={p.nationality_id || ''} onChange={(e) => set({ nationality_id: +e.target.value || null })}>
            <option value="">—</option>
            {catalog.countries.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </label>
        <label>{t('military_status')}
          <select value={p.military_status || ''} onChange={(e) => set({ military_status: e.target.value || null })}>
            <option value="">—</option>
            {catalog.military_statuses.map((k) => <option key={k} value={k}>{label('mil_' + k)}</option>)}
          </select>
        </label>
      </div>
      <label className="check"><input type="checkbox" checked={!!p.driving_licence} onChange={(e) => set({ driving_licence: e.target.checked })} /> {t('driving_licence')}</label>
      <label className="check"><input type="checkbox" checked={!!p.has_car} onChange={(e) => set({ has_car: e.target.checked })} /> {t('has_car')}</label>
    </section>
  );
}

/** Short videos that prove one claim each: a language, a skill, a past job. */
export function ClipsSection({ p, catalog }: { p: Profile; catalog: Catalog }) {
  const { t } = useI18n();
  const clips = p.clips || [];
  const langs = p.languages.map((l) => catalog.languages.find((c) => c.id === l.language_id)).filter(Boolean) as Catalog['languages'];
  return (
    <section id="clips">
      <h4><VideoIcon size={16} className="ico" /> {t('proof_clips')} <span className="muted small">{t('proof_clips_note')}</span></h4>
      {clips.length > 0 && (
        <div className="clip-grid">
          {clips.map((c) => (
            <div key={c.id} className="clip-item">
              <VideoPlayer videoId={c.id} src={c.play_url} poster={c.thumb_url} vtt={c.captions_vtt} />
              <span className="small">{c.clip?.type === 'language' ? '🗣 ' : ''}{c.clip?.label || label(c.clip?.type)}</span>
            </div>
          ))}
        </div>
      )}
      <div className="chips">
        {langs.filter((l) => !clips.some((c) => c.clip?.language_id === l.id)).map((l) => (
          <Link key={l.id} className="chip" to={`/me/clip?type=language&lang=${l.id}`}><Mic size={13} /> {t('speak_in').replace('{lang}', l.name)}</Link>
        ))}
        <Link className="chip" to="/me/clip?type=skill"><Plus size={13} /> {t('show_a_skill')}</Link>
      </div>
    </section>
  );
}

type Suggestions = {
  headline?: string; job_titles?: string[]; years_experience?: number; career_level?: string; education_level?: string;
  languages?: { language_id: number; code: string; name: string; level: Level }[];
  skills?: { id: number; name: string }[];
  experiences?: { title: string; company: string; is_current: boolean }[];
};

/** "We heard this in your Vesume": AI suggestions the candidate ticks; nothing is saved until Save. */
export function PrefillCard({ p, set }: { p: Profile; set: Set }) {
  const { t } = useI18n();
  const [sug, setSug] = useState<Suggestions | null>(null);
  const [picked, setPicked] = useState<Record<string, boolean>>({});
  const [hidden, setHidden] = useState(false);
  useEffect(() => {
    api<{ suggestions: Suggestions }>('/candidate/prefill').then((o) => {
      setSug(o.suggestions);
      setPicked(Object.fromEntries(Object.keys(o.suggestions || {}).map((k) => [k, true])));
    }).catch(() => undefined);
  }, []);
  if (!sug || hidden || Object.keys(sug).length === 0) return null;
  const rows: [string, string][] = [];
  if (sug.headline) rows.push(['headline', `${t('headline')}: ${sug.headline}`]);
  if (sug.job_titles) rows.push(['job_titles', `${t('job_titles')}: ${sug.job_titles.join(', ')}`]);
  if (sug.years_experience) rows.push(['years_experience', `${t('years_experience')}: ${sug.years_experience}`]);
  if (sug.career_level) rows.push(['career_level', `${t('career_level')}: ${label('cl_' + sug.career_level)}`]);
  if (sug.education_level) rows.push(['education_level', `${t('education_level')}: ${label('edu_' + sug.education_level)}`]);
  if (sug.languages) rows.push(['languages', `${t('languages')}: ${sug.languages.map((l) => `${l.name} (${label(l.level)})`).join(', ')}`]);
  if (sug.skills) rows.push(['skills', `${t('skills')}: ${sug.skills.map((s) => s.name).join(', ')}`]);
  if (sug.experiences) rows.push(['experiences', `${t('work_history')}: ${sug.experiences.map((e) => e.title + (e.company ? ' · ' + e.company : '')).join(', ')}`]);
  const apply = () => {
    const patch: Partial<Profile> = {};
    if (picked.headline && sug.headline) patch.headline = sug.headline;
    if (picked.job_titles && sug.job_titles) patch.job_titles = [...(p.job_titles || []), ...sug.job_titles].slice(0, 5);
    if (picked.years_experience && sug.years_experience) patch.years_experience = sug.years_experience;
    if (picked.career_level && sug.career_level) patch.career_level = sug.career_level;
    if (picked.education_level && sug.education_level) patch.education_level = sug.education_level;
    if (picked.languages && sug.languages) patch.languages = [...p.languages, ...sug.languages.map((l) => ({ language_id: l.language_id, code: l.code, level: l.level, heard: false as const }))];
    if (picked.skills && sug.skills) patch.skill_ids = [...p.skill_ids, ...sug.skills.map((s) => s.id)];
    if (picked.experiences && sug.experiences) patch.experiences = [...(p.experiences || []), ...sug.experiences.map((e) => ({ ...blankExp, title: e.title, company: e.company, is_current: e.is_current }))];
    set(patch);
    setHidden(true);
  };
  return (
    <div className="card prefill-card">
      <div className="row between"><strong><Sparkles size={16} className="ico" /> {t('prefill_title')}</strong>
        <button className="icon-btn" aria-label={t('close')} onClick={() => setHidden(true)}><X size={16} /></button></div>
      <p className="muted small">{t('prefill_note')}</p>
      {rows.map(([k, text]) => (
        <label key={k} className="check"><input type="checkbox" checked={!!picked[k]} onChange={(e) => setPicked({ ...picked, [k]: e.target.checked })} /> {text}</label>
      ))}
      <button className="btn primary small-btn" onClick={apply}>{t('prefill_apply')}</button>
    </div>
  );
}
