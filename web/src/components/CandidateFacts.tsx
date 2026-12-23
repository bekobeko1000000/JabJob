import { Briefcase, Car, GraduationCap, IdCard, Video as VideoIcon } from 'lucide-react';
import type { CandidateCard } from '../api';
import { label, useI18n } from '../i18n';
import VideoPlayer from './VideoPlayer';

/** The richer profile data on a candidate card: level, years, titles, work history, education, proof clips. */
export default function CandidateFacts({ c }: { c: CandidateCard }) {
  const { t } = useI18n();
  const year = (d: string | null) => (d ? d.slice(0, 4) : '');
  const facts = [
    c.career_level && label('cl_' + c.career_level),
    c.years_experience != null && c.years_experience > 0 && t('n_years').replace('{n}', String(c.years_experience)),
    c.education_level && label('edu_' + c.education_level),
    c.workplace && c.workplace !== 'any' && label('wp_' + c.workplace),
    c.job_status === 'open' && label('js_open'),
    c.age && t('age_n').replace('{n}', String(c.age)),
    c.nationality,
    c.military_status && label('mil_' + c.military_status),
  ].filter(Boolean) as string[];
  return (
    <div className="cand-facts">
      {facts.length > 0 && <div className="small">{facts.join(' · ')}</div>}
      {!!c.job_titles?.length && <div className="small"><IdCard size={13} className="ico" /> {c.job_titles.join(', ')}</div>}
      {(c.driving_licence || c.has_car) && (
        <div className="small"><Car size={13} className="ico" /> {[c.driving_licence && t('driving_licence'), c.has_car && t('has_car')].filter(Boolean).join(' · ')}</div>
      )}
      {!!c.experiences?.length && (
        <ul className="fact-list">
          {c.experiences.map((e, i) => (
            <li key={e.id ?? i}><Briefcase size={13} className="ico" /> <b>{e.title}</b>{e.company ? ` · ${e.company}` : ''}
              <span className="muted"> {year(e.date_start)}{e.date_start ? '–' : ''}{e.is_current ? t('present') : year(e.date_end)}</span>
              {e.summary && <div className="muted">{e.summary}</div>}</li>
          ))}
        </ul>
      )}
      {!!c.educations?.length && (
        <ul className="fact-list">
          {c.educations.map((e, i) => (
            <li key={e.id ?? i}><GraduationCap size={13} className="ico" /> {label('edu_' + e.level)}{e.field ? ` · ${e.field}` : ''}{e.school ? ` · ${e.school}` : ''}{e.year ? ` (${e.year})` : ''}</li>
          ))}
        </ul>
      )}
      {!!c.clips?.length && (
        <>
          <div className="small"><VideoIcon size={13} className="ico" /> <b>{t('proof_clips')}</b></div>
          <div className="clip-grid">
            {c.clips.map((v) => (
              <div key={v.id} className="clip-item" data-controls>
                <VideoPlayer videoId={v.id} src={v.play_url} poster={v.thumb_url} vtt={v.captions_vtt} />
                <span className="small">{v.clip?.label || label(v.clip?.type)}</span>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
