import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { api, type Catalog, type Me } from './api';
import { pushDevice } from './native';
import { usePoll } from './components/ui';

interface AuthState {
  me: Me | null;
  loading: boolean;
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
    setUnread(out.user?.unread || 0);
    setUnreadChats(out.user?.unread_chats || 0);
    return out.user;
  }, []);

  useEffect(() => {
    Promise.all([refresh(), api<Catalog>('/catalog').then(setCatalog)]).finally(() => setLoading(false));
  }, [refresh]);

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
    const limit = <T,>(p: Promise<T>) => Promise.race([p, new Promise((r) => setTimeout(r, 4000))]).catch(() => {});
    const device = pushDevice();
    if (device) await limit(api('/push/unregister', { token: device.token }));
    sessionStorage.removeItem('jj-push-sent');
    await limit(api('/auth/logout', {}));
    setMe(null);
    window.location.replace(to);
  };

  return <Ctx.Provider value={{ me, loading, catalog, refresh, logout, unread, setUnread, unreadChats, setUnreadChats }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
