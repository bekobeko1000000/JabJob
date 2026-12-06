import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowRightLeft, ChevronLeft, Layers, MessageCircle, Star } from 'lucide-react';
import { api, ApiError, serverUrl } from '../../api';
import { useI18n, type Key } from '../../i18n';
import { Avatar, PageSkeleton, useToast } from '../../components/ui';

interface Card { id: number; name: string; photo: string | null; headline: string; status: string; match_score: number; rating: number; has_answers: boolean }
interface Board { job: { id: number; title: string; state: string; has_questions: boolean; free_slots: number }; columns: { key: string; cards: Card[] }[] }

// Where a card may go from each column (the same steps as the rest of the app).
const NEXT: Record<string, string[]> = {
  sent: ['shortlisted', 'not_selected'],
  shortlisted: ['answer_questions', 'round2', 'hired', 'not_selected'],
  answer_questions: ['round2', 'hired', 'not_selected'],
  answers_sent: ['round2', 'hired', 'not_selected'],
  round2: ['hired', 'not_selected'],
  hired: [],
  not_selected: [],
};

export default function Pipeline() {
  const { id } = useParams();
  const { t } = useI18n();
  const toast = useToast();
  const [b, setB] = useState<Board | null>(null);
  const [drag, setDrag] = useState<Card | null>(null);
  const [over, setOver] = useState('');
  const [col, setCol] = useState('sent');
  const load = () => api<Board>(`/employer/jobs/${id}/pipeline`).then(setB);
  useEffect(() => { load(); }, [id]);

  const move = async (card: Card, to: string) => {
    if (!NEXT[card.status]?.includes(to)) return;
    try {
      await api(`/employer/applicants/${card.id}/move`, { to });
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
        <Link className="btn small-btn" to={`/employer/jobs/${b.job.id}/deck`}><Layers size={15} /> {t('review')}</Link>
      </div>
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
                  {card.has_answers && <span className="tag good">{t('answers_in')}</span>}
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
