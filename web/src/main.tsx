import { StrictMode, useState } from 'react';
import type { ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App';
import Connect from './pages/Connect';
import LaunchSplash from './components/LaunchSplash';
import { isAppShell, openServer, openTappedLinks, rememberAppOrigin, savedServer, setupPush, watchLaunchLink } from './native';
import { AuthProvider } from './auth';
import { ApiError, linkSource, reportError, track } from './api';
import { I18nProvider } from './i18n';
import { applySavedTheme, ThemeProvider } from './theme';
import { ToastProvider } from './components/ui';
import '@fontsource/instrument-serif/400.css';
import '@fontsource/instrument-serif/400-italic.css';
import '@fontsource-variable/inter-tight';
import '@fontsource/ibm-plex-sans-arabic/400.css';
import '@fontsource/ibm-plex-sans-arabic/500.css';
import '@fontsource/ibm-plex-sans-arabic/600.css';
import '@fontsource/ibm-plex-sans-arabic/700.css';
import '@fontsource/noto-naskh-arabic/400.css';
import '@fontsource/noto-naskh-arabic/600.css';
import './styles.css';
import './ui.css';
import './studio.css';
import './design.css';

applySavedTheme();
// Referral links (?ref=CODE): remember who invited this person until they sign up
{
  const ref = new URLSearchParams(location.search).get('ref');
  if (ref && /^[A-Za-z0-9]{3,20}$/.test(ref)) localStorage.setItem('jj-ref', ref);
}

rememberAppOrigin();
if (!isAppShell() && !sessionStorage.getItem('jj-opened')) {
  sessionStorage.setItem('jj-opened', '1');
  track('app_open', { source: linkSource() });
}

window.addEventListener('error', (e) => reportError(e.message, e.error?.stack));
window.addEventListener('unhandledrejection', (e) => {
  const r = e.reason;
  // Failed API calls are shown to the user already; report only real crashes.
  if (r instanceof ApiError) return;
  reportError(String(r?.message || r), r?.stack);
});

// Installed app: the bundled shell plays the logo animation, then goes straight to the saved
// server, or asks for one. On the web, ?splash=1 previews the animation.
const shell = isAppShell();
const params = new URLSearchParams(location.search);
const wantsConnect = params.has('connect');
const goStraight = shell && !!savedServer() && !wantsConnect;

function WithSplash({ show, onDone, children }: { show: boolean; onDone?: () => void; children: ReactNode }) {
  const [splash, setSplash] = useState(show);
  if (splash) return <LaunchSplash fade={!onDone} onDone={() => { onDone?.(); if (!onDone) setSplash(false); }} />;
  return <>{children}</>;
}
// Push permission and token are asked during the logo animation
const pushReady = shell ? setupPush() : Promise.resolve();
const launchLink = shell ? watchLaunchLink() : null;
if (!shell) openTappedLinks();
const openSaved = async () => {
  await pushReady;
  openServer(savedServer(), (await launchLink?.()) || location.pathname);
};

createRoot(document.getElementById('root')!).render(
  shell ? (
    <StrictMode>
      <ThemeProvider>
        <I18nProvider>
          <WithSplash show={!wantsConnect} onDone={goStraight ? openSaved : undefined}>
            <Connect />
          </WithSplash>
        </I18nProvider>
      </ThemeProvider>
    </StrictMode>
  ) : (
  <StrictMode>
    <ThemeProvider>
      <I18nProvider>
        <ToastProvider>
          <WithSplash show={params.has('splash')}>
            <AuthProvider>
              <BrowserRouter>
                <App />
              </BrowserRouter>
            </AuthProvider>
          </WithSplash>
        </ToastProvider>
      </I18nProvider>
    </ThemeProvider>
  </StrictMode>
  ),
);
