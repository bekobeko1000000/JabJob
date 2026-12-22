import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowRightLeft, ChevronLeft, Layers, MessageCircle, SlidersHorizontal, Star } from 'lucide-react';
import { api, ApiError, serverUrl, type EmployerApplicant, type Label as JLabel } from '../../api';
import { useAuth } from '../../auth';
import { activeCount, CandidateFilterFields, Sheet, toParams, type FilterValues } from '../../components/Filters';
import { OfferSheet, ReasonSheet } from '../../components/ApplicantTools';
import { useI18n, type Key } from '../../i18n';
import { Avatar, PageSkeleton, useToast } from '../../components/ui';

interface Card { id: number; name: string; photo: string | null; headline: string; status: string; match_score: number; rating: number; has_answers: boolean; screening_open?: boolean; questions_expired?: boolean; withdrawn?: boolean; labels?: JLabel[]; score?: number | null }
interface Board { job: { id: number; title: string; state: string; has_questions: boolean; free_slots: number; pay?: number | null; pay_period?: string | null; place?: string | null }; columns: { key: string; cards: Card[] }[] }

// Where a card may go from each column (the same steps as the rest of the app).
const NEXT: Record<string, string[]> = {
  sent: ['shortlisted', 'not_selected'],
  shortlisted: ['answer_questions', 'round2', 'offer', 'hired', 'not_selected'],
  answer_questions: ['round2', 'offer', 'hired', 'not_selected'],
  answers_sent: ['round2', 'offer', 'hired', 'not_selected'],
  round2: ['offer', 'hired', 'not_selected'],
  offer: ['hired', 'not_selected'],
  hired: [],
  not_selected: ['shortlisted'],
};

export default function Pipeline() {
  const { id } = useParams();
  const { t } = useI18n();
  const toast = useToast();
  const [b, setB] = useState<Board | null>(null);
  const [drag, setDrag] = useState<Card | null>(null);
  const [over, setOver] = useState('');
  const [col, setCol] = useState('sent');
  const { catalog } = useAuth();
  const [f, setF] = useState<FilterValues>({});
  const [sheet, setSheet] = useState(false);
  const [labels, setLabels] = useState<JLabel[]>([]);
  const [rejecting, setRejecting] = useState<Card | null>(null);
  const [offering, setOffering] = useState<Card | null>(null);
  const fKey = JSON.stringify(f);
  const load = () => {
    const params = toParams(f);
    if (f.lang) { params.set('lang_code', f.lang); params.delete('lang'); }
    return api<Board>(`/employer/jobs/${id}/pipeline?` + params.toString()).then(setB);
  };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, [id, fKey]);
  useEffect(() => { api<{ labels: JLabel[] }>('/employer/labels').then((o) => setLabels(o.labels)).catch(() => undefined); }, []);

  const move = async (card: Card, to: string, reason?: string) => {
    if (!NEXT[card.status]?.includes(to)) return;
    if (to === 'not_selected' && !reason) { setRejecting(card); return; }
    if (to === 'offer') { setOffering(card); return; }
    if (to === 'hired' && !confirm(t('hire_q').replace('{name}', card.name))) return;
    try {
      await api(`/employer/applicants/${card.id}/move`, { to, reason });
      toast(t('moved_to').replace('{col}', t(('col_' + to) as Key)), 'good');
      load();
    } catch (e) {
      const err = e as ApiError;
      toast(err.message, 'bad');
    }
  };

  if (!b) return <PageSkeleton />;
  const colName = (k: string) => t(('col_' + k) as Key);
  return (
    <div className="page pipeline-page">
      <div className="page-head">
        <Link to={`/employer/jobs/${b.job.id}`} className="icon-btn" aria-label={t('back')}><ChevronLeft size={22} className="flip-rtl" /></Link>
        <div className="row-main">
          <h1 className="page-title">{t('pipeline')}</h1>
          <div className="muted small">{b.job.title}</div>
        </div>
        <button className={'btn small-btn' + (activeCount(f) ? ' soft' : '')} onClick={() => setSheet(true)}>
          <SlidersHorizontal size={15} /> {activeCount(f) || ''}
        </button>
        <Link className="btn small-btn" to={`/employer/jobs/${b.job.id}/deck`}><Layers size={15} /> {t('review')}</Link>
      </div>
      {catalog && (
        <Sheet open={sheet} title={t('filters')} onClose={() => setSheet(false)} onReset={() => setF({})}>
          <CandidateFilterFields f={f} set={(k, v) => setF((x) => ({ ...x, [k]: v }))} catalog={catalog} labels={labels} applicants />
        </Sheet>
      )}
      <ReasonSheet open={!!rejecting} name={rejecting?.name || ''} onClose={() => setRejecting(null)}
        onPick={(reason) => { const c = rejecting!; setRejecting(null); move(c, 'not_selected', reason); }} />
      <OfferSheet open={!!offering} onClose={() => setOffering(null)}
        app={offering && ({ id: offering.id, candidate: { name: offering.name } } as EmployerApplicant)}
        defaults={{ pay: b.job.pay, period: b.job.pay_period, place: b.job.place }}
        onSent={() => { setOffering(null); toast(t('moved_to').replace('{col}', colName('offer')), 'good'); load(); }} />
      {/* Phones: one column at a time, picked from these chips */}
      <div className="pipe-tabs">
        {b.columns.map((c) => (
          <button key={c.key} className={'chip' + (col === c.key ? ' on' : '')} onClick={() => setCol(c.key)}>
            {colName(c.key)} <b>{c.cards.length}</b>
          </button>
        ))}
      </div>
      <div className="board">
        {b.columns.map((c) => (
          <section key={c.key} className={'board-col col-' + c.key + (col === c.key ? ' shown' : '') + (over === c.key ? ' over' : '')}
            onDragOver={(e) => { if (drag && NEXT[drag.status]?.includes(c.key)) { e.preventDefault(); setOver(c.key); } }}
            onDragLeave={() => setOver('')}
            onDrop={() => { setOver(''); if (drag) move(drag, c.key); setDrag(null); }}>
            <header><span>{colName(c.key)}</span><b>{c.cards.length}</b></header>
            {c.cards.length === 0 && <div className="board-empty">{t('col_empty')}</div>}
            {c.cards.map((card) => (
              <article key={card.id} className="board-card" draggable={NEXT[card.status]?.length > 0}
                onDragStart={() => setDrag(card)} onDragEnd={() => setDrag(null)}>
                <div className="board-card-head">
                  <Avatar name={card.name} src={serverUrl(card.photo)} size={36} />
                  <div className="row-main">
                    <strong>{card.name}</strong>
                    {card.headline && <span className="muted small one-line">{card.headline}</span>}
                  </div>
                </div>
                <div className="board-card-meta">
                  {card.match_score > 0 && <span className="match-pill high">{card.match_score}%</span>}
                  {card.rating > 0 && <span className="stars-mini"><Star size={13} fill="currentColor" /> {card.rating}</span>}
                  {card.screening_open && <span className="tag warn">{t('screen_tag')}</span>}
                  {card.questions_expired && <span className="tag warn">{t('time_over')}</span>}
                  {card.has_answers && <span className="tag good">{t('answers_in')}</span>}
                  {!!card.score && <span className="stars-mini"><Star size={13} /> {card.score}</span>}
                  {card.withdrawn && <span className="tag warn">{t('withdrew')}</span>}
                  {(card.labels || []).map((l) => <span key={l.id} className={'chip label-chip on c' + (l.color % 6)}>{l.name}</span>)}
                </div>
                <div className="board-card-actions">
                  {NEXT[card.status]?.length > 0 && (
                    <label className="move-select">
                      <ArrowRightLeft size={14} />
                      <select value="" aria-label={t('move_to')} onChange={(e) => move(card, e.target.value)}>
                        <option value="" disabled>{t('move_to')}</option>
                        {NEXT[card.status].map((k) => <option key={k} value={k}>{colName(k)}</option>)}
                      </select>
                    </label>
                  )}
                  {!['sent', 'not_selected'].includes(card.status) && (
                    <Link className="icon-btn" to={`/messages/${card.id}`} aria-label={t('message')}><MessageCircle size={17} /></Link>
                  )}
                </div>
              </article>
            ))}
          </section>
        ))}
      </div>
    </div>
  );
}
