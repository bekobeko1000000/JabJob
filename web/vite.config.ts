import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// In development the API is proxied to Odoo so the session cookie is same-origin.
const odoo = process.env.ODOO_URL || 'http://localhost:8069';
const storage = process.env.STORAGE_URL || 'http://localhost:8333';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: true,
    proxy: {
      '/api': { target: odoo, changeOrigin: false },
      '/web': { target: odoo, changeOrigin: false },
      // videos (JABJOB_S3_PUBLIC_URL=same-origin); Host is kept because it is signed
      '/jabjob-videos': { target: storage, changeOrigin: false },
    },
  },
});
