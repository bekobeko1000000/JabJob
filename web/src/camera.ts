import { inApp } from './native';

/** Why the camera did not open, as far as the phone tells us. "slow": no answer yet, usually the
 *  phone's own question is still open. */
export type CameraProblem = 'denied' | 'busy' | 'none' | 'unsupported' | 'slow' | 'other';

export class CameraError extends Error {
  constructor(public problem: CameraProblem, public code: string) {
    super(code);
  }
}

const problemOf = (name: string): CameraProblem =>
  name === 'NotAllowedError' || name === 'SecurityError' ? 'denied'
    : name === 'NotReadableError' || name === 'AbortError' || name === 'InvalidStateError' ? 'busy'
      : name === 'NotFoundError' ? 'none' : 'other';

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** Camera and microphone. A camera that is still held by something else is tried a second time, and
 *  a phone that can't give the size or side we ask for gives what it has. */
export async function openCamera(facing: 'user' | 'environment'): Promise<MediaStream> {
  if (!navigator.mediaDevices?.getUserMedia) throw new CameraError('unsupported', 'NoMediaDevices');
  const wanted = { video: { facingMode: facing, width: { ideal: 720 }, height: { ideal: 1280 } }, audio: true };
  const nameOf = (e: unknown) => (e as Error)?.name || 'Error';
  try {
    return await navigator.mediaDevices.getUserMedia(wanted);
  } catch (e) {
    const problem = problemOf(nameOf(e));
    if (problem === 'denied' || problem === 'none') throw new CameraError(problem, nameOf(e));
    if (problem === 'busy') await wait(800);
    try {
      return await navigator.mediaDevices.getUserMedia(problem === 'busy' ? wanted : { video: true, audio: true });
    } catch (e2) {
      throw new CameraError(problemOf(nameOf(e2)), nameOf(e2));
    }
  }
}

/** Some iPhones answer our request for a tall picture with a wide one, showing only a strip of the
 *  face. Asking the other way round gives the tall picture. */
export async function askUpright(stream: MediaStream) {
  await stream.getVideoTracks()[0]?.applyConstraints({ width: { ideal: 1280 }, height: { ideal: 720 } });
}

const isIos = () => /iPhone|iPad|iPod/.test(navigator.userAgent);

/** Where JabJob is running. On iPhones a Home Screen shortcut and a page inside another app look
 *  just like the installed app, but have no JabJob page in Settings. */
export function runningIn(): 'app' | 'shortcut' | 'other app' | 'browser' {
  if (inApp()) return 'app';
  if ((navigator as { standalone?: boolean }).standalone) return 'shortcut';
  return isIos() && !/Safari\//.test(navigator.userAgent) ? 'other app' : 'browser';
}

/** iPhone app: the JabJob page in the phone's Settings (the app hands such links to iOS). */
export const cameraSettingsUrl = () => (inApp() && isIos() ? 'app-settings:' : null);

/** The phone's camera, opened from a file button, needs no permission in a browser. Inside the
 *  installed app it uses the app's own permission, so it can't help when that was refused. */
export const phoneCameraWorks = (problem: CameraProblem) => !(inApp() && problem === 'denied');

/** What to say, as a text key. */
export function cameraMessage(problem: CameraProblem) {
  if (problem === 'denied') {
    const where = runningIn();
    if (where === 'app') return isIos() ? 'camera_denied_ios' : 'camera_denied_android';
    if (where === 'other app') return 'camera_unsupported';
    return where === 'shortcut' ? 'camera_denied_shortcut' : 'camera_denied_web';
  }
  if (problem === 'busy') return 'camera_busy';
  if (problem === 'slow') return 'camera_slow';
  if (problem === 'unsupported') return 'camera_unsupported';
  return 'camera_error';
}
