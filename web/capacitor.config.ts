import type { CapacitorConfig } from '@capacitor/cli';

// The installed app opens the JabJob server's web app (see src/native.ts).
// Build with VITE_APP_SERVER_URL=https://your-server to preset the address.
const config: CapacitorConfig = {
  appId: 'com.jabjob.app',
  appName: 'JabJob',
  webDir: 'dist',
  server: {
    androidScheme: 'https',
    // Only JabJob's own pages open inside the app. Anything else (WhatsApp, maps, websites) opens
    // in the phone's own app or browser, so people never get stuck on an outside page.
    // A self-hosted server needs its host added here (see README "Mobile app").
    allowNavigation: ['jabjobs.com', '*.jabjobs.com'],
    // Shown when the app cannot reach the server (no internet): a local page with "Try again".
    errorPath: 'offline.html',
  },
  android: {
    allowMixedContent: false,
    // No debugging of the WebView in store builds
    webContentsDebuggingEnabled: false,
  },
  ios: {
    contentInset: 'never',
  },
  plugins: {
    // Show notifications while the app is open too
    PushNotifications: { presentationOptions: ['badge', 'sound', 'alert'] },
  },
};

export default config;
