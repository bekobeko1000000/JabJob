import { useEffect, useMemo, useRef, useState } from 'react';
import { Check, ChevronDown, Search, X } from 'lucide-react';
import type { Catalog } from '../api';
import { useI18n } from '../i18n';
import { Sheet } from './Filters';

export type PickOption = { id: number | string; name: string; alt?: string; category_id?: number | null; popular?: boolean };

/** Lower case, no Arabic diacritics, one spelling for alef / taa marbuta / yaa: "مُحاسِب" finds "محاسب". */
export const norm = (s: string) =>
  (s || '')
    .toLowerCase()
    .replace(/[ً-ٰٟـ]/g, '')
    .replace(/[أإآ]/g, 'ا')
    .replace(/ة/g, 'ه')
    .replace(/ى/g, 'ي')
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim();

/** Every word typed must start a word of the name (either language) or of its category. */
export function matches(o: PickOption, q: string, catName = '') {
  if (!q) return true;
  const hay = ' ' + norm(`${o.name} ${o.alt || ''} ${catName}`);
  return norm(q).split(' ').every((w) => hay.includes(' ' + w) || (w.length > 2 && hay.includes(w)));
}

/**
 * A field that opens a searchable list, like Wuzzuf's job title box: type in English or Arabic,
 * narrow by category, or scroll the grouped list. Single or multiple choice.
 */
export default function SearchPicker({
  options, value, onChange, multiple = false, title, placeholder, categories, allLabel, className = '', name,
}: {
  options: PickOption[];
  value: (number | string)[];
  onChange: (v: (number | string)[]) => void;
  multiple?: boolean;
  title: string;
  placeholder?: string;
  categories?: Catalog['categories'];
  allLabel?: string;
  className?: string;
  name?: string;
}) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState('');
  const [cat, setCat] = useState<number | 'all' | 'popular'>('all');
  const input = useRef<HTMLInputElement>(null);
  const catName = useMemo(() => new Map((categories || []).map((c) => [c.id, c.name])), [categories]);
  const byId = useMemo(() => new Map(options.map((o) => [String(o.id), o])), [options]);
  const chosen = value.map((v) => byId.get(String(v))).filter(Boolean) as PickOption[];
  const hasPopular = options.some((o) => o.popular);

  useEffect(() => {
    if (open) {
      setQ('');
      setCat('all');
      setTimeout(() => input.current?.focus(), 250);
    }
  }, [open]);

  const groups = useMemo(() => {
    const list = options.filter((o) =>
      (cat === 'all' || (cat === 'popular' ? o.popular : o.category_id === cat)) &&
      matches(o, q, o.category_id ? catName.get(o.category_id) : ''));
    if (!categories || q || cat !== 'all') return [{ key: 'r', title: '', items: list.slice(0, 200) }];
    const out: { key: string; title: string; items: PickOption[] }[] = [];
    if (hasPopular) out.push({ key: 'p', title: t('popular_titles'), items: list.filter((o) => o.popular) });
    categories.forEach((c) => {
      const items = list.filter((o) => o.category_id === c.id && !o.popular);
      if (items.length) out.push({ key: 'c' + c.id, title: c.name, items });
    });
    return out;
  }, [options, q, cat, categories, catName, hasPopular, t]);
  const count = groups.reduce((a, g) => a + g.items.length, 0);

  const toggle = (o: PickOption) => {
    const id = o.id;
    if (!multiple) {
      onChange(value.map(String).includes(String(id)) ? [] : [id]);
      setOpen(false);
      return;
    }
    onChange(value.map(String).includes(String(id)) ? value.filter((v) => String(v) !== String(id)) : [...value, id]);
  };

  return (
    <>
      <div className={'picker-field ' + className} role="button" tabIndex={0} aria-label={title} data-name={name}
        onClick={() => setOpen(true)} onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && setOpen(true)}>
        <Search size={17} className="picker-ico" />
        {chosen.length === 0 ? (
          <span className="picker-ph">{placeholder || t('search_titles')}</span>
        ) : multiple ? (
          <span className="picker-chips">
            {chosen.map((o) => (
              <span key={o.id} className="picker-chip">
                {o.name}
                <button type="button" aria-label={t('remove')} onClick={(e) => { e.stopPropagation(); toggle(o); }}><X size={13} /></button>
              </span>
            ))}
          </span>
        ) : (
          <span className="picker-value">{chosen[0].name}</span>
        )}
        <ChevronDown size={17} className="picker-chev" />
      </div>
      <Sheet open={open} title={title} onClose={() => setOpen(false)} footer={false}>
        <div className="picker-sheet">
          <div className="picker-search">
            <Search size={17} />
            <input ref={input} value={q} onChange={(e) => setQ(e.target.value)} placeholder={placeholder || t('search_titles')} dir="auto" />
            {q && <button type="button" className="icon-btn" aria-label={t('clear')} onClick={() => setQ('')}><X size={16} /></button>}
          </div>
          {categories && (
            <div className="picker-cats">
              <button type="button" className={'chip' + (cat === 'all' ? ' on' : '')} onClick={() => setCat('all')}>{allLabel || t('all_categories')}</button>
              {hasPopular && <button type="button" className={'chip' + (cat === 'popular' ? ' on' : '')} onClick={() => setCat('popular')}>{t('popular_titles')}</button>}
              {categories.filter((c) => options.some((o) => o.category_id === c.id)).map((c) => (
                <button type="button" key={c.id} className={'chip' + (cat === c.id ? ' on' : '')} onClick={() => setCat(c.id)}>{c.name}</button>
              ))}
            </div>
          )}
          {multiple && chosen.length > 0 && (
            <div className="picker-chosen">
              {chosen.map((o) => <button type="button" key={o.id} className="chip on" onClick={() => toggle(o)}>{o.name} <X size={12} /></button>)}
            </div>
          )}
          <div className="picker-list">
            {count === 0 && <p className="muted picker-empty">{t('no_titles_found')}</p>}
            {groups.map((g) => g.items.length > 0 && (
              <div key={g.key} className="picker-group">
                {g.title && <div className="picker-group-title">{g.title}</div>}
                {g.items.map((o) => {
                  const on = value.map(String).includes(String(o.id));
                  return (
                    <button type="button" key={o.id} className={'picker-row' + (on ? ' on' : '')} onClick={() => toggle(o)}>
                      <span className="picker-row-main">
                        <span className="picker-row-name">{o.name}</span>
                        {(o.alt || (q && o.category_id)) && (
                          <span className="picker-row-sub">{[o.alt, q && o.category_id ? catName.get(o.category_id) : ''].filter(Boolean).join(' · ')}</span>
                        )}
                      </span>
                      {on && <Check size={18} className="picker-check" />}
                    </button>
                  );
                })}
              </div>
            ))}
          </div>
          {multiple && (
            <div className="picker-foot">
              <button type="button" className="btn primary block" onClick={() => setOpen(false)}>
                {t('done')}{chosen.length ? ` (${chosen.length})` : ''}
              </button>
            </div>
          )}
        </div>
      </Sheet>
    </>
  );
}

/** The job title list from the catalogue, with the 15 role templates marked as popular. */
export const titleOptions = (catalog: Catalog): PickOption[] =>
  catalog.roles.map((r) => ({ id: r.id, name: r.name, alt: r.alt, category_id: r.category_id, popular: !r.is_title }));
