import { ChevronRight } from 'lucide-react';
import type { CandidateCard, Video } from '../api';
import { tr } from '../i18n';

export interface Story { video: Video; label: string; question?: string }

/** The videos on a candidate card: answers to the job's questions first when they came for a job, then the
 *  Vesume and the proof clips. */
export function stories(c: CandidateCard): Story[] {
  const answers = (c.answers || []).map((v, i, all) => ({
    video: v, question: v.question || '', label: tr('story_answer_n').replace('{n}', String(i + 1)).replace('{total}', String(all.length)),
  }));
  const out: Story[] = [...answers];
  if (c.vesume) out.push({ video: c.vesume, label: tr('story_vesume') });
  (c.clips || []).forEach((v) => out.push({ video: v, label: v.clip?.label || tr('story_clip') }));
  return out;
}

/** The question on top of an answer. */
export function StoryQuestion({ story }: { story?: Story }) {
  return story?.question ? <span className="story-question" dir="auto">{story.question}</span> : null;
}

/** "Next video 2/4": without it people think the first video is the only one. */
export function NextVideo({ index, count, onNext }: { index: number; count: number; onNext: () => void }) {
  if (count < 2) return null;
  return (
    <button type="button" className="next-video" onClick={onNext}>
      {tr('next_video')} <b dir="ltr">{index + 1}/{count}</b> <ChevronRight size={16} className="flip-rtl" />
    </button>
  );
}
