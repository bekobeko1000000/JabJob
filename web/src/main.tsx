import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App';
import Connect from './pages/Connect';
import { isAppShell, openServer, rememberAppOrigin, savedServer } from './native';
import { AuthProvider } from './auth';
import { I18nProvider } from './i18n';
import './styles.css';

rememberAppOrigin();

// Installed app: the bundled shell goes straight to the saved server, or asks for one.
const shell = isAppShell();
const wantsConnect = new URLSearchParams(location.search).has('connect');
if (shell && savedServer() && !wantsConnect) {
  openServer(savedServer(), location.pathname === '/' ? '/' : location.pathname);
}

createRoot(document.getElementById('root')!).render(
  shell ? (
    <StrictMode>
      <I18nProvider>
        <Connect />
      </I18nProvider>
    </StrictMode>
  ) : (
  <StrictMode>
    <I18nProvider>
      <AuthProvider>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </AuthProvider>
    </I18nProvider>
  </StrictMode>
  ),
);
