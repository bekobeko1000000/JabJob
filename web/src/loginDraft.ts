// People leave the sign-in page to read their code in WhatsApp. Phones often drop the page (or
// close the app) meanwhile, so what they already did is kept until the code runs out.
const KEY = 'jj-login';
const LIVE = 'jj-login-live';
const CODE_LIFE = 10 * 60 * 1000;

export interface LoginDraft {
  phone: string;
  channel: 'whatsapp' | 'sms';
  smsAvailable: boolean;
  as: string | null;
  next: string | null;
  at: number;
}

export function saveLoginDraft(d: Omit<LoginDraft, 'at'>) {
  localStorage.setItem(KEY, JSON.stringify({ ...d, at: Date.now() }));
  sessionStorage.setItem(LIVE, '1');
}

export function loginDraft(): LoginDraft | null {
  try {
    const d = JSON.parse(localStorage.getItem(KEY) || 'null') as LoginDraft | null;
    return d && Date.now() - d.at < CODE_LIFE ? d : null;
  } catch {
    return null;
  }
}

export const clearLoginDraft = () => localStorage.removeItem(KEY);

/** The app was closed while they fetched the code and now starts on its first page: the sign-in
 *  page to go back to. Once per start, so "home" still works. */
export function interruptedLogin(): string | null {
  if (sessionStorage.getItem(LIVE)) return null;
  const d = loginDraft();
  if (!d) return null;
  sessionStorage.setItem(LIVE, '1');
  const p = new URLSearchParams();
  if (d.as) p.set('as', d.as);
  if (d.next) p.set('next', d.next);
  return '/login?' + p;
}
