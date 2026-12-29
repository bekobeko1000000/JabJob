/**
 * Mobile app shell (Capacitor, Android and iOS).
 *
 * The installed app opens the JabJob server's web app inside its own WebView,
 * so the app, the API and the videos are one HTTPS origin (cookies, camera and
 * uploads work exactly as in a phone browser). The server address is either
 * baked in at build time (VITE_APP_SERVER_URL) or entered once on the
 * "Connect" screen and remembered.
 *
 * The bundled copy of the app (served by the shell at https://localhost on
 * Android, capacitor://localhost on iOS) only shows that Connect screen.
 */
import { Capacitor, registerPlugin } from '@capacitor/core';

const SERVER_KEY = 'jj-server';
const PUSH_KEY = 'jj-push';
const PUSH_OPEN_KEY = 'jj-push-open';
/** Push needs the Firebase file (Android) and push signing (iOS); release builds set VITE_PUSH=1. */
const PUSH_ON = import.meta.env.VITE_PUSH === '1';
const APP_ORIGIN_KEY = 'jj-app-origin';
export const DEFAULT_SERVER = (import.meta.env.VITE_APP_SERVER_URL as string | undefined) || '';

/** True in the bundled shell inside the installed app (https://localhost on Android,
 *  capacitor://localhost on iOS). The native bridge is also present on the server's pages once
 *  the app has opened them, so the origin is what tells the shell apart. */
export function isAppShell(): boolean {
  return Capacitor.isNativePlatform() && location.hostname === 'localhost';
}

/** Inside the installed iPhone app, on any page (not in Safari). */
export const isIosApp = () => Capacitor.isNativePlatform() && Capacitor.getPlatform() === 'ios';

/** Base of links people share or scan (job links, skill cards, QR codes): VITE_SHARE_ORIGIN when
 *  set, otherwise this page's own address. In the installed app, whose own address only exists
 *  inside the phone, the live web app. */
export function shareOrigin(): string {
  const set = import.meta.env.VITE_SHARE_ORIGIN as string | undefined;
  if (set) return set.replace(/\/$/, '');
  if (isAppShell()) return 'https://app.jabjobs.com';
  return location.origin;
}

/** A native plugin, only inside the installed app. Calls reject if this app version lacks it. */
const plugins: Record<string, unknown> = {};
function plugin<T>(name: string): T | null {
  if (!Capacitor.isNativePlatform()) return null;
  return (plugins[name] ||= registerPlugin<T & object>(name)) as T;
}

/** Light tap feedback: the phone's haptic engine in the app (iPhone and Android), vibration on
 *  Android browsers, nothing elsewhere. */
export function nativeHaptic(ms = 10) {
  const h = plugin<{ impact: (o: { style: string }) => Promise<void> }>('Haptics');
  if (h) {
    Promise.resolve().then(() => h.impact({ style: ms > 14 ? 'MEDIUM' : 'LIGHT' })).catch(() => navigator.vibrate?.(ms));
    return;
  }
  navigator.vibrate?.(ms);
}

/** The phone's share sheet (native in the app, Web Share in browsers). False if neither exists
 *  or the person cancelled, so the caller can fall back to a WhatsApp link. */
export async function nativeShare(o: { title?: string; text?: string; url?: string }): Promise<boolean> {
  const s = plugin<{ share: (o: { title?: string; text?: string; url?: string; dialogTitle?: string }) => Promise<unknown> }>('Share');
  try {
    if (s) {
      try {
        await s.share({ ...o, dialogTitle: o.title });
        return true;
      } catch (e) {
        // Cancelled by the person: stop here. Plugin missing in this app version: try Web Share.
        if (!/unimplemented|not implemented/i.test(String((e as { code?: string })?.code || e))) return false;
      }
    }
    if (navigator.share) {
      await navigator.share(o);
      return true;
    }
  } catch {
    /* cancelled */
  }
  return false;
}

/** True when this page runs inside the installed app (shell or the server's pages). */
export function inApp(): boolean {
  return Capacitor.isNativePlatform() || !!sessionStorage.getItem(APP_ORIGIN_KEY);
}

/** Plans are sold on the website only: both stores require their own billing for digital
 * purchases inside apps, so the installed app hides prices and checkout. */
export function hidePlanSales(): boolean {
  return inApp();
}

export function savedServer(): string {
  return localStorage.getItem(SERVER_KEY) || DEFAULT_SERVER;
}

export function normaliseServer(input: string): string {
  let url = input.trim();
  if (!url) return '';
  if (!/^https?:\/\//i.test(url)) url = 'https://' + url;
  return url.replace(/\/+$/, '');
}

/** Shell only: does the server answer, with JabJob behind it? Loads a small picture, because that
 *  works across addresses and fails on an error page or a Wi-Fi sign-in page. A server that is down
 *  usually never answers, hence the time limit. */
export function serverAnswers(server: string, ms = 10000): Promise<boolean> {
  return new Promise((resolve) => {
    const img = new Image();
    const end = (ok: boolean) => { clearTimeout(timer); img.onload = img.onerror = null; resolve(ok); };
    const timer = setTimeout(() => { end(false); img.src = ''; }, ms);
    img.onload = () => end(true);
    img.onerror = () => end(false);
    img.src = `${server}/favicon.svg?t=${Date.now()}`;
  });
}

/** Go to the server's pages. Returns the full address, to go there again if it doesn't open. */
export function openServer(server: string, path = '/'): string {
  localStorage.setItem(SERVER_KEY, server);
  // A tapped notification opens its own screen (a tapped link, given as the path, comes first)
  const open = localStorage.getItem(PUSH_OPEN_KEY);
  if (open && open.startsWith('/') && path === '/') path = open;
  localStorage.removeItem(PUSH_OPEN_KEY);
  const target = new URL(path, server + '/');
  target.searchParams.set('jjapp', location.origin);
  target.searchParams.set('jjplat', Capacitor.getPlatform());
  const push = localStorage.getItem(PUSH_KEY);
  if (push) target.searchParams.set('jjpush', push);
  location.replace(target.toString());
  return target.toString();
}

/** On the server's pages: remember that we are inside the app, for "Change server". */
export function rememberAppOrigin() {
  const params = new URLSearchParams(location.search);
  const origin = params.get('jjapp');
  if (origin && /^(https?|capacitor):\/\/localhost$/.test(origin)) {
    sessionStorage.setItem(APP_ORIGIN_KEY, origin);
    params.delete('jjapp');
    const push = params.get('jjpush');
    const plat = params.get('jjplat');
    if (plat === 'android' || plat === 'ios') sessionStorage.setItem('jj-platform', plat);
    if (push && (plat === 'android' || plat === 'ios')) localStorage.setItem('jj-push-device', JSON.stringify({ token: push, platform: plat }));
    params.delete('jjpush');
    params.delete('jjplat');
    const qs = params.toString();
    history.replaceState(null, '', location.pathname + (qs ? '?' + qs : '') + location.hash);
  }
}

type LinkEvents = {
  getLaunchUrl: () => Promise<{ url?: string } | undefined>;
  addListener: (event: 'appUrlOpen', fn: (e: { url: string }) => void) => Promise<unknown>;
};
/** The page a tapped JabJob link points to, or null when it is not a link to this server. */
function pathOf(url: string | undefined, server: string): string | null {
  try {
    const u = new URL(url || '');
    return u.origin === new URL(server).origin ? u.pathname + u.search + u.hash : null;
  } catch {
    return null;
  }
}

/** Shell only: listen for the link that opened the app. Call at start; the returned function
 *  gives the page to open, or null when the app was opened from its icon. */
export function watchLaunchLink(): () => Promise<string | null> {
  const app = plugin<LinkEvents>('App');
  let last: string | undefined;
  app?.addListener('appUrlOpen', (e) => { last = e.url; }).catch(() => {});
  return async () => {
    if (!last) last = (await app?.getLaunchUrl().catch(() => undefined))?.url;
    return pathOf(last, savedServer());
  };
}

/** The job page (/j/...) in a copied text such as a whole WhatsApp message, or null. */
export function linkPath(text: string): string | null {
  for (const [url] of text.matchAll(/https?:\/\/[^\s<>"]+/gi)) {
    try {
      const u = new URL(url);
      const ours = u.origin === location.origin || /^(app\.|www\.)?jabjobs\.com$/.test(u.hostname);
      const job = u.pathname.match(/^\/j\/[\w-]+/);
      if (ours && job) return job[0] + u.search;
    } catch {
      /* not an address */
    }
  }
  return null;
}

/** On the server's pages inside the iPhone app: open a JabJob link tapped while the app is running.
 *  (On Android MainActivity does this.) */
export function openTappedLinks() {
  plugin<LinkEvents>('App')?.addListener('appUrlOpen', (e) => {
    const path = pathOf(e.url, location.origin);
    if (path && path !== location.pathname + location.search + location.hash) location.assign(path);
  }).catch(() => {});
}

/** Link back to the shell's Connect screen (only inside the app). */
export function changeServerUrl(): string | null {
  const origin = isAppShell() ? location.origin : sessionStorage.getItem(APP_ORIGIN_KEY);
  return origin ? origin + '/?connect=1' : null;
}

/** Shell only: ask for notification permission and get this phone's push token, which
 *  openServer() hands to the server's pages. Waits at most `ms` so the launch stays quick. */
let pushOnce: Promise<void> | null = null;
export function setupPush(ms = 3000): Promise<void> {
  if (!pushOnce) pushOnce = registerPush(ms);
  return pushOnce;
}

async function registerPush(ms: number): Promise<void> {
  if (!isAppShell() || !PUSH_ON) return;
  try {
    const { PushNotifications } = await import('@capacitor/push-notifications');
    const got = new Promise<void>((resolve) => {
      PushNotifications.addListener('registration', (t) => { localStorage.setItem(PUSH_KEY, t.value); resolve(); });
      PushNotifications.addListener('registrationError', () => resolve());
    });
    PushNotifications.addListener('pushNotificationActionPerformed', (a) => {
      const path = a.notification.data?.path;
      if (typeof path === 'string') localStorage.setItem(PUSH_OPEN_KEY, path);
    });
    let perm = await PushNotifications.checkPermissions();
    if (perm.receive === 'prompt' || perm.receive === 'prompt-with-rationale') perm = await PushNotifications.requestPermissions();
    if (perm.receive !== 'granted') return;
    await PushNotifications.register();
    await Promise.race([got, new Promise((r) => setTimeout(r, ms))]);
  } catch {
    /* push is optional */
  }
}

/** Server pages inside the app: the phone's push token, if the shell passed one. */
export function pushDevice(): { token: string; platform: string } | null {
  try {
    return JSON.parse(localStorage.getItem('jj-push-device') || 'null');
  } catch {
    return null;
  }
}

/** Share a file (the Vesume video, the hired card) to TikTok, Instagram, WhatsApp Status and the
 *  rest of the phone's share sheet. Browsers with Web Share for files (iPhone Safari, Chrome on
 *  Android) share it directly; the installed app writes it to its cache and opens the native share
 *  sheet. Elsewhere the file is downloaded. Returns 'shared', 'saved' or 'cancelled'. */
export async function shareFile(blob: Blob, filename: string, text?: string): Promise<'shared' | 'saved' | 'cancelled'> {
  const file = new File([blob], filename, { type: blob.type });
  const fs = plugin<{ writeFile: (o: { path: string; data: string; directory: string }) => Promise<{ uri: string }> }>('Filesystem');
  const s = plugin<{ share: (o: { title?: string; text?: string; files?: string[]; dialogTitle?: string }) => Promise<unknown> }>('Share');
  if (fs && s) {
    try {
      const { uri } = await fs.writeFile({ path: filename, data: await toBase64(blob), directory: 'CACHE' });
      try {
        await s.share({ files: [uri], text, dialogTitle: text ? undefined : filename });
        return 'shared';
      } catch {
        return 'cancelled';
      }
    } catch {
      /* this app version has no Filesystem plugin: try Web Share */
    }
  }
  if (navigator.canShare?.({ files: [file] })) {
    try {
      await navigator.share({ files: [file], text });
      return 'shared';
    } catch (e) {
      if ((e as Error)?.name === 'AbortError') return 'cancelled';
    }
  }
  saveFile(blob, filename);
  return 'saved';
}

/** Download a file to the phone or computer. */
export function saveFile(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

function toBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(',')[1] || '');
    r.onerror = () => reject(r.error);
    r.readAsDataURL(blob);
  });
}
