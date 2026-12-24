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

const isIos = () => /iPhone|iPad|iPod/.test(navigator.userAgent);

/** iPhone app: the JabJob page in the phone's Settings (the app hands such links to iOS). */
export const cameraSettingsUrl = () => (inApp() && isIos() ? 'app-settings:' : null);

/** The phone's camera, opened from a file button, needs no permission in a browser. Inside the
 *  installed app it uses the app's own permission, so it can't help when that was refused. */
export const phoneCameraWorks = (problem: CameraProblem) => !(inApp() && problem === 'denied');

/** What to say, as a text key. */
export function cameraMessage(problem: CameraProblem) {
  if (problem === 'denied') return !inApp() ? 'camera_denied_web' : isIos() ? 'camera_denied_ios' : 'camera_denied_android';
  if (problem === 'busy') return 'camera_busy';
  if (problem === 'slow') return 'camera_slow';
  if (problem === 'unsupported') return 'camera_unsupported';
  return 'camera_error';
}
