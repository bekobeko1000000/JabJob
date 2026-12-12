import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, serverUrl } from '../api';
import { useI18n } from '../i18n';
import { Avatar } from './ui';
import MatchScreen from './MatchScreen';
import type { Match } from '../pages/candidate/Interested';

/** Shows "It's a match" once for each employer who shortlisted this candidate after they applied. */
export default function CandidateMatches({ name, photo }: { name: string; photo: string | null }) {
  const { t } = useI18n();
  const nav = useNavigate();
  const [list, setList] = useState<Match[]>([]);
  useEffect(() => { api<{ matches: Match[] }>('/candidate/matches').then((o) => setList(o.matches)).catch(() => {}); }, []);
  const m = list[0];
  if (!m) return null;
  const seen = (go?: string) => {
    api('/candidate/matches/seen', { ids: [m.applicant_id] }).catch(() => {});
    setList((xs) => xs.slice(1));
    if (go) nav(go);
  };
  const employer = m.employer || t('confidential_company');
  return (
    <MatchScreen
      left={<Avatar name={name} src={photo} size={96} />}
      right={<Avatar name={employer} src={serverUrl(m.employer_photo)} size={96} />}
      text={t('match_candidate').replace('{employer}', employer).replace('{job}', m.job.title)}
      primary={{ label: t('match_next_candidate'), onClick: () => seen(`/me/applications/${m.applicant_id}`) }}
      secondary={{ label: t('keep_looking'), onClick: () => seen() }}
    />
  );
}
