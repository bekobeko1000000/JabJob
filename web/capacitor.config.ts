import type { CapacitorConfig } from '@capacitor/cli';

// The installed app opens the JabJob server's web app (see src/native.ts).
// Build with VITE_APP_SERVER_URL=https://your-server to preset the address.
const config: CapacitorConfig = {
  appId: 'com.jabjob.app',
  appName: 'JabJob',
  webDir: 'dist',
  server: {
    androidScheme: 'https',
    // The server address is chosen at runtime, so allow navigating to it.
    allowNavigation: ['*'],
  },
  android: {
    allowMixedContent: false,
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
