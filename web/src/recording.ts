/** Which video format this phone should record in.
 *  iPhone and Safari: MP4 first. Since iOS 18.4 they also say yes to WebM, but do not reliably play
 *  their own WebM recordings back. Everything else records WebM; the server turns it into MP4. */
export function videoMimeType(): string {
  if (typeof MediaRecorder === 'undefined') return '';
  const mp4 = ['video/mp4', 'video/mp4;codecs=avc1,mp4a'];
  const webm = ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm'];
  // Every browser on an iPhone is Safari inside, and says so here
  const apple = /^Apple/.test(navigator.vendor || '');
  return (apple ? [...mp4, ...webm] : [...webm, ...mp4]).find((m) => MediaRecorder.isTypeSupported(m)) || '';
}
