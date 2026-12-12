/** Progress bars across the top of a swipe card, one per story (Vesume, clips, answers). */
export default function StoryBars({ count, index }: { count: number; index: number }) {
  return (
    <div className="story-bars" aria-hidden="true">
      {Array.from({ length: count }, (_, i) => <span key={i} className={i < index ? 'done' : i === index ? 'on' : ''} />)}
    </div>
  );
}
