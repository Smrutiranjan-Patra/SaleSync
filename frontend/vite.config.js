import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// In development (npm run dev) /api is proxied to the FastAPI server.
// In Docker, nginx does the same proxying (see nginx.conf).
if (process.env.NETLIFY === 'true' && !process.env.VITE_API_URL) {
  throw new Error(
    'VITE_API_URL is not set. In Netlify: Site configuration → Environment variables → add VITE_API_URL ' +
      'with your backend URL (e.g. https://salesync-api.onrender.com), then redeploy.',
  );
}

export default defineConfig({
  plugins: [react()],
  build: { chunkSizeWarningLimit: 800 },
  server: {
    port: 5173,
    proxy: {
      '/api': process.env.VITE_API_PROXY || 'http://localhost:8000',
    },
  },
});
