import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { api, REACH, SIGNED_OUT, isUnreachable, type Catalog, type Me } from './api';
import { pushDevice } from './native';
import { clearScriptDraft } from './scriptDraft';
import { usePoll } from './components/ui';

interface AuthState {
  me: Me | null;
  loading: boolean;
  /** Could not ask the server who is signed in: not the same as signed out. */
  unknown: boolean;
  /** The server has said who is signed in, or that nobody is. Until then, show neither side. */
  known: boolean;
  catalog: Catalog | null;
  refresh: () => Promise<Me | null>;
  /** Sign out, then open a page (the start page by default) */
  logout: (to?: string) => Promise<void>;
  /** Unread notifications (the bell). */
  unread: number;
  setUnread: (n: number) => void;
  /** Unread chat messages (the Messages tab). */
  unreadChats: number;
  setUnreadChats: (n: number) => void;
}

const Ctx = createContext<AuthState>(null as unknown as AuthState);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const [unknown, setUnknown] = useState(false);
  const [known, setKnown] = useState(false);
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [unread, setUnread] = useState(0);
  const [unreadChats, setUnreadChats] = useState(0);

  const refresh = useCallback(async () => {
    const out = await api<{ user: Me | null }>('/me');
    // WhatsApp messages follow the language the person uses the app in
    const lang = localStorage.getItem('jj_lang') || 'en';
    if (out.user && out.user.lang !== lang) {
      api('/auth/lang', { lang }).then(() => { out.user!.lang = lang; }).catch(() => {});
    }
    // Installed app: link this phone's push token to the signed-in account (once per session)
    const device = pushDevice();
    if (out.user && device && sessionStorage.getItem('jj-push-sent') !== device.token + out.user.id) {
      api('/push/register', device).then(() => sessionStorage.setItem('jj-push-sent', device.token + out.user!.id)).catch(() => {});
    }
    setMe(out.user);
    setUnknown(false);
    setKnown(true);
    setUnread(out.user?.unread || 0);
    setUnreadChats(out.user?.unread_chats || 0);
    return out.user;
  }, []);

  useEffect(() => {
    let off = false;
    let timer = 0;
    // No answer: keep asking until there is one, never send a signed-in person to the sign-in page
    const who = async (): Promise<void> => {
      try {
        await refresh();
      } catch {
        if (off) return;
        setUnknown(true);
        timer = window.setTimeout(who, 5000);
      }
    };
    const lists = (): Promise<void> => api<Catalog>('/catalog').then(setCatalog)
      .catch(() => { if (!off) window.setTimeout(lists, 5000); });
    Promise.all([who(), lists()]).finally(() => setLoading(false));
    const now = () => { window.clearTimeout(timer); if (isUnreachable()) who(); };
    window.addEventListener('online', now);
    return () => { off = true; window.clearTimeout(timer); window.removeEventListener('online', now); };
  }, [refresh]);

  // The server ended the session while the app was open: the pages then show the sign-in screen
  // and come back to where the person was.
  useEffect(() => {
    const out = () => setMe(null);
    window.addEventListener(SIGNED_OUT, out);
    return () => window.removeEventListener(SIGNED_OUT, out);
  }, []);

  // Keep the bell's count fresh while the app is open
  usePoll(() => {
    if (me) api<{ unread: number; unread_chats: number }>('/inbox/unread').then((x) => {
      setUnread(x.unread);
      setUnreadChats(x.unread_chats);
    }).catch(() => {});
  }, 30000, [me?.id]);

  // Sign-out must always work, even on a slow or failing network (store review checks it):
  // each call gets a time limit, local state is cleared whatever happens, and the page is
  // reloaded so nothing from the old account stays in memory.
  const logout = async (to = '/') => {
    clearScriptDraft();
    const limit = <T,>(p: Promise<T>) => Promise.race([p, new Promise((r) => setTimeout(r, 4000))]).catch(() => {});
    const device = pushDevice();
    if (device) await limit(api('/push/unregister', { token: device.token }));
    sessionStorage.removeItem('jj-push-sent');
    await limit(api('/auth/logout', {}));
    setMe(null);
    window.location.replace(to);
  };

  return <Ctx.Provider value={{ me, loading, unknown, known, catalog, refresh, logout, unread, setUnread, unreadChats, setUnreadChats }}>{children}</Ctx.Provider>;
}

/** True while JabJob can't be reached (no internet, or the server is restarting). */
export function useUnreachable() {
  const [v, setV] = useState(isUnreachable);
  useEffect(() => {
    const on = () => setV(isUnreachable());
    window.addEventListener(REACH, on);
    return () => window.removeEventListener(REACH, on);
  }, []);
  return v;
}

export const useAuth = () => useContext(Ctx);
