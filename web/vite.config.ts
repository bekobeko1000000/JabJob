import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// In development the API is proxied to Odoo so the session cookie is same-origin.
const odoo = process.env.ODOO_URL || 'http://localhost:8069';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: true,
    proxy: {
      '/api': { target: odoo, changeOrigin: false },
      '/web': { target: odoo, changeOrigin: false },
    },
  },
});
