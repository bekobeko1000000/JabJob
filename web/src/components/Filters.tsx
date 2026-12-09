import { useEffect, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';
import type { Catalog, Label as JLabel } from '../api';
import { label, useI18n } from '../i18n';

export type FilterValues = Record<string, string>;

/** Number of filters that are set (for the "Filters (3)" button). */
export const activeCount = (f: FilterValues, ignore: string[] = []) =>
  Object.entries(f).filter(([k, v]) => v && !ignore.includes(k)).length;

/** Only the set values, as URL params. */
export const toParams = (f: FilterValues) =>
  new URLSearchParams(Object.entries(f).filter(([, v]) => v) as [string, string][]);

/** Bottom sheet on phones, a centred panel on wider screens. */
export function Sheet({ open, title, onClose, onReset, children, count, footer = true }: {
  open: boolean; title: string; onClose: () => void; onReset?: () => void; children: ReactNode; count?: number; footer?: boolean;
}) {
  const { t } = useI18n();
  useEffect(() => {
    if (!open) return;
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    document.addEventListener('keydown', esc);
    document.body.classList.add('sheet-open');
    return () => { document.removeEventListener('keydown', esc); document.body.classList.remove('sheet-open'); };
  }, [open, onClose]);
  if (!open) return null;
  return createPortal(
    <div className="sheet-backdrop" onClick={onClose}>
      <div className="sheet" role="dialog" aria-modal="true" aria-label={title} onClick={(e) => e.stopPropagation()}>
        <div className="sheet-head">
          <strong>{title}</strong>
          <button className="icon-btn" aria-label={t('close')} onClick={onClose}><X size={18} /></button>
        </div>
        <div className="sheet-body">{children}</div>
        {footer && (
          <div className="sheet-foot">
            {onReset && <button className="btn ghost" onClick={onReset}>{t('reset')}</button>}
            <button className="btn primary" onClick={onClose}>{t('show_results')}{count !== undefined ? ` (${count})` : ''}</button>
          </div>
        )}
      </div>
    </div>,
    document.body,
  );
}

/** Single-choice chips that can be cleared by tapping the chosen one again. */
function Pick({ value, options, onChange }: { value: string; options: { id: string; name: string }[]; onChange: (v: string) => void }) {
  return (
    <div className="chips">
      {options.map((o) => (
        <button key={o.id} type="button" className={'chip' + (value === o.id ? ' on' : '')} onClick={() => onChange(value === o.id ? '' : o.id)}>{o.name}</button>
      ))}
    </div>
  );
}

function Field({ title, children }: { title: string; children: ReactNode }) {
  return <div className="sheet-field"><label className="field-label">{title}</label>{children}</div>;
}

const cityList = (catalog: Catalog) => {
  const seen = new Map<string, string>();
  catalog.areas.forEach((a) => seen.set(a.city, a.city_name || a.city));
  return [...seen.entries()].map(([id, name]) => ({ id, name })).sort((a, b) => a.name.localeCompare(b.name));
};

/** Job search filters (candidate side), like Wuzzuf's: category, level, workplace, type, years, education, date, pay. */
export function JobFilterFields({ f, set, catalog }: { f: FilterValues; set: (k: string, v: string) => void; catalog: Catalog }) {
  const { t } = useI18n();
  return (
    <>
      <Field title={t('categories')}>
        <select value={f.category_id || ''} onChange={(e) => set('category_id', e.target.value)}>
          <option value="">{t('any')}</option>
          {catalog.categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
      </Field>
      <Field title={t('pick_role')}>
        <select value={f.role_id || ''} onChange={(e) => set('role_id', e.target.value)}>
          <option value="">{t('all_roles')}</option>
          {catalog.roles.filter((r) => !f.category_id || String(r.category_id) === f.category_id).map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
        </select>
      </Field>
      <Field title={t('city')}>
        <Pick value={f.city || ''} options={cityList(catalog)} onChange={(v) => set('city', v)} />
      </Field>
      <Field title={t('career_level')}>
        <Pick value={f.career_level || ''} options={catalog.career_levels.map((k) => ({ id: k, name: label('cl_' + k) }))} onChange={(v) => set('career_level', v)} />
      </Field>
      <Field title={t('workplace')}>
        <Pick value={f.workplace || ''} options={catalog.workplaces.map((k) => ({ id: k, name: label('wp_' + k) }))} onChange={(v) => set('workplace', v)} />
      </Field>
      <Field title={t('job_types')}>
        <Pick value={f.availability || ''} options={catalog.availability.map((k) => ({ id: k, name: label(k) }))} onChange={(v) => set('availability', v)} />
      </Field>
      <Field title={t('my_years')}>
        <input type="number" min={0} max={40} value={f.years || ''} onChange={(e) => set('years', e.target.value)} />
      </Field>
      <Field title={t('education_level')}>
        <Pick value={f.education_level || ''} options={catalog.education_levels.map((k) => ({ id: k, name: label('edu_' + k) }))} onChange={(v) => set('education_level', v)} />
      </Field>
      <Field title={t('date_posted')}>
        <Pick value={f.posted_within || ''} options={['today', '3d', 'week', 'month'].map((k) => ({ id: k, name: label('posted_' + k) }))} onChange={(v) => set('posted_within', v)} />
      </Field>
      <Field title={t('min_pay')}>
        <input type="number" min={0} step={500} value={f.pay_min || ''} onChange={(e) => set('pay_min', e.target.value)} />
      </Field>
      <Field title={t('sort_by')}>
        <Pick value={f.sort || ''} options={[{ id: '', name: t('best_match') }, { id: 'newest', name: t('newest') }]} onChange={(v) => set('sort', v)} />
      </Field>
    </>
  );
}

/** Candidate filters (employer side): used by talent search and inside a job's applicants. */
export function CandidateFilterFields({ f, set, catalog, labels, applicants }: {
  f: FilterValues; set: (k: string, v: string) => void; catalog: Catalog; labels?: JLabel[]; applicants?: boolean;
}) {
  const { t } = useI18n();
  return (
    <>
      {applicants && (
        <>
          <Field title={t('sort_by')}>
            <Pick value={f.sort || ''} options={[{ id: 'match', name: t('best_match') }, { id: 'newest', name: t('newest') }, { id: 'score', name: t('team_score') }]} onChange={(v) => set('sort', v)} />
          </Field>
          <Field title={t('min_match')}>
            <Pick value={f.min_match || ''} options={['50', '70', '85'].map((k) => ({ id: k, name: k + '%+' }))} onChange={(v) => set('min_match', v)} />
          </Field>
          <label className="check"><input type="checkbox" checked={!!f.answered} onChange={(e) => set('answered', e.target.checked ? '1' : '')} /> {t('answered_only')}</label>
          {labels && labels.length > 0 && (
            <Field title={t('labels')}>
              <Pick value={f.label_id || ''} options={labels.map((l) => ({ id: String(l.id), name: l.name }))} onChange={(v) => set('label_id', v)} />
            </Field>
          )}
          <Field title={t('min_team_score')}>
            <Pick value={f.min_score || ''} options={['3', '4', '4.5'].map((k) => ({ id: k, name: '★ ' + k + '+' }))} onChange={(v) => set('min_score', v)} />
          </Field>
        </>
      )}
      <Field title={t('categories')}>
        <select value={f.category_id || ''} onChange={(e) => set('category_id', e.target.value)}>
          <option value="">{t('any')}</option>
          {catalog.categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
      </Field>
      <Field title={t('city')}>
        <Pick value={f.city || ''} options={cityList(catalog)} onChange={(v) => set('city', v)} />
      </Field>
      <Field title={t('career_level')}>
        <Pick value={f.career_level || ''} options={catalog.career_levels.map((k) => ({ id: k, name: label('cl_' + k) }))} onChange={(v) => set('career_level', v)} />
      </Field>
      <Field title={t('years_experience')}>
        <div className="row">
          <input type="number" min={0} placeholder={t('from')} value={f.years_min || ''} onChange={(e) => set('years_min', e.target.value)} />
          <input type="number" min={0} placeholder={t('to')} value={f.years_max || ''} onChange={(e) => set('years_max', e.target.value)} />
        </div>
      </Field>
      <Field title={t('language_at_least')}>
        <div className="row">
          <select value={f.lang || ''} onChange={(e) => set('lang', e.target.value)}>
            <option value="">{t('any')}</option>
            {catalog.languages.map((l) => <option key={l.id} value={l.code}>{l.name}</option>)}
          </select>
          <select value={f.lang_level || ''} onChange={(e) => set('lang_level', e.target.value)} disabled={!f.lang}>
            <option value="">{t('any')}</option>
            {catalog.levels.map((lv) => <option key={lv} value={lv}>{label(lv)}</option>)}
          </select>
        </div>
      </Field>
      <Field title={t('education_min')}>
        <Pick value={f.education_level || ''} options={catalog.education_levels.filter((k) => k !== 'none').map((k) => ({ id: k, name: label('edu_' + k) }))} onChange={(v) => set('education_level', v)} />
      </Field>
      <Field title={t('workplace')}>
        <Pick value={f.workplace || ''} options={catalog.workplaces.map((k) => ({ id: k, name: label('wp_' + k) }))} onChange={(v) => set('workplace', v)} />
      </Field>
      <Field title={t('job_status')}>
        <Pick value={f.job_status || ''} options={['active', 'open'].map((k) => ({ id: k, name: label('js_' + k) }))} onChange={(v) => set('job_status', v)} />
      </Field>
      <Field title={t('max_expected_pay')}>
        <input type="number" min={0} step={500} value={f.pay_max || ''} onChange={(e) => set('pay_max', e.target.value)} />
      </Field>
      <Field title={t('age')}>
        <div className="row">
          <input type="number" min={16} placeholder={t('from')} value={f.age_min || ''} onChange={(e) => set('age_min', e.target.value)} />
          <input type="number" min={16} placeholder={t('to')} value={f.age_max || ''} onChange={(e) => set('age_max', e.target.value)} />
        </div>
      </Field>
      <Field title={t('nationality')}>
        <select value={f.nationality_id || ''} onChange={(e) => set('nationality_id', e.target.value)}>
          <option value="">{t('any')}</option>
          {catalog.countries.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
      </Field>
      <label className="check"><input type="checkbox" checked={!!f.clips} onChange={(e) => set('clips', e.target.checked ? '1' : '')} /> {t('has_proof_clips')}</label>
      <label className="check"><input type="checkbox" checked={!!f.licence} onChange={(e) => set('licence', e.target.checked ? '1' : '')} /> {t('driving_licence')}</label>
      <label className="check"><input type="checkbox" checked={!!f.has_car} onChange={(e) => set('has_car', e.target.checked ? '1' : '')} /> {t('has_car')}</label>
    </>
  );
}
