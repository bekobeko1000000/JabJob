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
import { Capacitor } from '@capacitor/core';

const SERVER_KEY = 'jj-server';
const APP_ORIGIN_KEY = 'jj-app-origin';
export const DEFAULT_SERVER = (import.meta.env.VITE_APP_SERVER_URL as string | undefined) || '';

/** True in the bundled shell inside the installed app. */
export function isAppShell(): boolean {
  return Capacitor.isNativePlatform();
}

/** True when this page runs inside the installed app (shell or the server's pages). */
export function inApp(): boolean {
  return isAppShell() || !!sessionStorage.getItem(APP_ORIGIN_KEY);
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

export function openServer(server: string, path = '/') {
  localStorage.setItem(SERVER_KEY, server);
  const target = new URL(path, server + '/');
  target.searchParams.set('jjapp', location.origin);
  location.replace(target.toString());
}

/** On the server's pages: remember that we are inside the app, for "Change server". */
export function rememberAppOrigin() {
  const params = new URLSearchParams(location.search);
  const origin = params.get('jjapp');
  if (origin && /^(https?|capacitor):\/\/localhost$/.test(origin)) {
    sessionStorage.setItem(APP_ORIGIN_KEY, origin);
    params.delete('jjapp');
    const qs = params.toString();
    history.replaceState(null, '', location.pathname + (qs ? '?' + qs : '') + location.hash);
  }
}

/** Link back to the shell's Connect screen (only inside the app). */
export function changeServerUrl(): string | null {
  const origin = isAppShell() ? location.origin : sessionStorage.getItem(APP_ORIGIN_KEY);
  return origin ? origin + '/?connect=1' : null;
}
