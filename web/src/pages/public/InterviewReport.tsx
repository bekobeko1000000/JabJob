// The manager's interview pack: the candidate's profile in place of a CV, their Vesume, the
// interview recording, the summary and evaluation, the team's scores and the transcript.
// Opened from a private link (30 days); prints cleanly as a PDF.
import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { Printer, Sparkles, Star, Video } from 'lucide-react';
import { api, serverUrl, type CandidateCard, type Scorecard } from '../../api';
import { label, useI18n } from '../../i18n';
import { localTime, PageSkeleton } from '../../components/ui';
import CandidateFacts from '../../components/CandidateFacts';
import VideoPlayer from '../../components/VideoPlayer';
import { LogoMark } from '../../components/Logo';
import { ReportView, Transcript, type IQuestion, type IReport, type IRow } from '../employer/InterviewRoom';
import { mmss } from '../../interviewCall';
import '../../interview.css';

interface Pack {
  job: { title: string; company: string }; candidate: CandidateCard | null; name: string; interviewer: string | null;
  date: string; duration_seconds: number; questions: IQuestion[]; transcript: IRow[]; notes: string; report: IReport;
  recording: { play_url: string | null } | null; scorecards: Scorecard[];
  score_summary: { count: number; average: number | null; hire: number; maybe: number; no: number }; expires: string | null;
}

export default function InterviewReport() {
  const { token } = useParams();
  const { t, lang } = useI18n();
  const [pack, setPack] = useState<Pack | null>(null);
  const [error, setError] = useState('');
  const [showTx, setShowTx] = useState(false);
  useEffect(() => {
    api<{ report: Pack }>(`/public/interview-report/${token}`).then((x) => setPack(x.report))
      .catch((e) => setError(e.status === 404 ? t('iv_report_gone') : e.message));
  }, [token]); // eslint-disable-line react-hooks/exhaustive-deps
  if (error) return <div className="page narrow-page"><LogoMark size={40} /><p className="error">{error}</p></div>;
  if (!pack) return <PageSkeleton />;
  const c = pack.candidate;
  const s = pack.score_summary;
  return (
    <div className="page iv-page iv-pack">
      <div className="iv-pack-head">
        <LogoMark size={34} />
        <div className="col" style={{ gap: 2, flex: 1 }}>
          <span className="muted small">{t('iv_pack_title')} · {pack.job.company}</span>
          <h1 className="page-title" style={{ margin: 0 }}>{pack.name}</h1>
          <span className="small">{pack.job.title} · {localTime(pack.date, lang)} · {mmss(pack.duration_seconds)}{pack.interviewer ? ` · ${pack.interviewer}` : ''}</span>
        </div>
        <button className="btn soft no-print" onClick={() => window.print()}><Printer size={15} /> {t('iv_print')}</button>
      </div>

      <div className="iv-grid wide-left">
        <div className="col" style={{ gap: 14 }}>
          <section className="card iv-card">
            <h3><Sparkles size={17} className="ico" /> {t('iv_summary')}</h3>
            <ReportView report={pack.report || {}} questions={pack.questions} />
          </section>
          {pack.recording?.play_url && (
            <section className="card iv-card">
              <h3><Video size={17} className="ico" /> {t('iv_recording')}</h3>
              <video className="iv-playback" src={serverUrl(pack.recording.play_url)} controls playsInline preload="metadata" />
            </section>
          )}
          <section className="card iv-card">
            <button className="btn ghost small-btn no-print" onClick={() => setShowTx(!showTx)}>{t('iv_transcript')} ({pack.transcript.length})</button>
            <div className={showTx ? '' : 'print-only'}><Transcript rows={pack.transcript} /></div>
          </section>
        </div>
        <div className="col" style={{ gap: 14 }}>
          <section className="card iv-card">
            <h3><Star size={17} className="ico" /> {t('iv_team_scores')}</h3>
            {s.count ? (
              <p className="small"><b>★ {s.average}</b> · {t('rec_yes')} {s.hire} · {t('rec_maybe')} {s.maybe} · {t('rec_no')} {s.no}</p>
            ) : <p className="muted small">{t('no_scores')}</p>}
            {pack.scorecards.map((sc) => (
              <div key={sc.id} className="iv-answer">
                <strong className="small">{sc.user} · ★ {sc.overall}{sc.recommend ? ` · ${t(('rec_' + sc.recommend) as any)}` : ''}</strong>
                {sc.note && <p className="small">{sc.note}</p>}
              </div>
            ))}
            {pack.notes && <><h4 className="section-label">{t('iv_interviewer_notes')}</h4><p className="small pre">{pack.notes}</p></>}
          </section>
          {c && (
            <section className="card iv-card">
              <h3>{t('iv_profile')}</h3>
              {c.headline && <p className="small"><b>{c.headline}</b></p>}
              <p className="small muted">{[c.area, c.roles.join(', '), c.experience && label(String(c.experience))].filter(Boolean).join(' · ')}</p>
              {!!c.languages.length && <p className="small">{c.languages.map((l) => `${l.name} (${label(l.level)})`).join(' · ')}</p>}
              {!!c.skills.length && <div className="chips">{c.skills.map((x) => <span key={x} className="chip">{x}</span>)}</div>}
              <CandidateFacts c={c} />
              {c.vesume?.play_url && (
                <div className="no-print">
                  <h4 className="section-label">{t('iv_vesume')}</h4>
                  <VideoPlayer src={serverUrl(c.vesume.play_url)} poster={serverUrl(c.vesume.thumb_url ?? null)} vtt={c.vesume.captions_vtt} />
                </div>
              )}
            </section>
          )}
          <p className="muted small">{t('iv_pack_private')}{pack.expires ? ` ${localTime(pack.expires, lang, { day: 'numeric', month: 'short' })}` : ''}</p>
        </div>
      </div>
    </div>
  );
}
