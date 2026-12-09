import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Briefcase, Languages, Sparkles } from 'lucide-react';
import { api, uploadVideo, type Profile, type UploadInstructions, type Video } from '../../api';
import { useAuth } from '../../auth';
import Recorder, { type Take } from '../../components/Recorder';
import { PageSkeleton, useToast } from '../../components/ui';
import { tr, useI18n } from '../../i18n';

type ClipType = 'language' | 'skill' | 'experience';

/** Proof clip: up to 30 seconds that prove one claim (a language, a skill, a past job). */
export default function ClipNew() {
  const { t } = useI18n();
  const { catalog } = useAuth();
  const nav = useNavigate();
  const toast = useToast();
  const [params] = useSearchParams();
  const [p, setP] = useState<Profile | null>(null);
  const [type, setType] = useState<ClipType | null>((params.get('type') as ClipType) || null);
  const [langId, setLangId] = useState<number>(+(params.get('lang') || 0));
  const [skillId, setSkillId] = useState<number>(+(params.get('skill') || 0));
  const [expId, setExpId] = useState<number>(+(params.get('exp') || 0));
  const [labelText, setLabelText] = useState('');
  const [recording, setRecording] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState('');
  useEffect(() => { api<Profile>('/candidate/profile').then(setP); }, []);
  if (!p || !catalog) return <PageSkeleton />;

  const lang = catalog.languages.find((l) => l.id === langId);
  const skill = catalog.skills.find((s) => s.id === skillId);
  const exp = (p.experiences || []).find((e) => e.id === expId);
  const prompt = type === 'language' ? tr('clip_prompt_language').replace('{lang}', lang?.name || '')
    : type === 'skill' ? tr('clip_prompt_skill').replace('{skill}', skill?.name || labelText)
      : tr('clip_prompt_experience').replace('{job}', exp ? exp.title + (exp.company ? ' · ' + exp.company : '') : labelText);
  const ready = (type === 'language' && !!lang) || (type === 'skill' && (!!skill || !!labelText.trim()))
    || (type === 'experience' && (!!exp || !!labelText.trim()));

  const onAccept = async (take: Take, takeCount: number) => {
    setError('');
    setRecording(false);
    setProgress(0);
    try {
      const created = await api<{ video: Video; upload: UploadInstructions }>('/candidate/videos', {
        kind: 'clip', clip_type: type, language_id: langId || undefined, skill_id: skillId || undefined,
        label: labelText.trim() || (exp ? exp.title : undefined), mime_type: take.mimeType, language_code: lang?.code,
      });
      await uploadVideo(created.upload, take.blob, setProgress);
      await api(`/candidate/videos/${created.video.id}/complete`, { duration: take.duration, take_count: takeCount });
      await api(`/candidate/videos/${created.video.id}/publish`, { experience_id: expId || undefined });
      toast(t('clip_saved'));
      nav('/me/profile#clips');
    } catch (e: any) {
      setError(e.message);
      setProgress(null);
    }
  };

  const myLangs = p.languages.map((l) => catalog.languages.find((c) => c.id === l.language_id)).filter(Boolean) as typeof catalog.languages;
  const langOptions = myLangs.length ? myLangs : catalog.languages.slice(0, 6);
  const skillOptions = catalog.skills.filter((s) => p.skill_ids.includes(s.id));

  return (
    <div className="page narrow-page">
      <span className="studio-kicker">{t('proof_clips')}</span>
      <h1 className="page-title">{t('clip_title')}</h1>
      <p className="muted">{t('clip_sub')}</p>
      {progress !== null ? (
        <div className="center">
          <p>{t('uploading')} {progress}%</p>
          <div className="progress"><div style={{ width: `${progress}%` }} /></div>
        </div>
      ) : (
        <>
          <div className="choice-grid">
            {([['language', Languages, 'clip_language'], ['skill', Sparkles, 'clip_skill'], ['experience', Briefcase, 'clip_experience']] as const).map(([k, Icon, key]) => (
              <button key={k} className={'choice' + (type === k ? ' on' : '')} onClick={() => setType(k)}>
                <Icon size={22} /><span>{t(key)}</span>
              </button>
            ))}
          </div>
          {type === 'language' && (
            <div className="chips">
              {langOptions.map((l) => <button key={l.id} className={'chip' + (l.id === langId ? ' on' : '')} onClick={() => setLangId(l.id)}>{l.name}</button>)}
            </div>
          )}
          {type === 'skill' && (
            <>
              <div className="chips">
                {skillOptions.map((s) => <button key={s.id} className={'chip' + (s.id === skillId ? ' on' : '')} onClick={() => { setSkillId(s.id); setLabelText(''); }}>{s.name}</button>)}
              </div>
              <label>{t('or_name_it')}<input value={labelText} maxLength={60} onChange={(e) => { setLabelText(e.target.value); setSkillId(0); }} /></label>
            </>
          )}
          {type === 'experience' && (
            (p.experiences || []).some((e) => e.id) ? (
              <div className="chips">
                {(p.experiences || []).filter((e) => e.id).map((e) => (
                  <button key={e.id} className={'chip' + (e.id === expId ? ' on' : '')} onClick={() => setExpId(e.id!)}>{e.title}{e.company ? ' · ' + e.company : ''}</button>
                ))}
              </div>
            ) : (
              <label>{t('job_title')}<input value={labelText} maxLength={60} onChange={(e) => setLabelText(e.target.value)} /></label>
            )
          )}
          {ready && <p className="question-text">{prompt}</p>}
          <button className="btn primary block big" disabled={!ready} onClick={() => setRecording(true)}>{t('record_clip')}</button>
        </>
      )}
      {recording && (
        <Recorder mode="reply" question={prompt} maxSeconds={30} thinkSeconds={10} label={t('proof_clips') + ' · 30s'}
          onAccept={onAccept} onClose={() => setRecording(false)} />
      )}
      {error && <p className="error">{error}</p>}
    </div>
  );
}
