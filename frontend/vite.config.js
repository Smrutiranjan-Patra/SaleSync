import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// In development (npm run dev) /api is proxied to the FastAPI server.
// In Docker, nginx does the same proxying (see nginx.conf).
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
