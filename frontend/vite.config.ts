import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev server proxies API and WebSocket traffic to the FastAPI backend.
export default defineConfig({
  plugins: [react()],
  css: {
    // Inline (empty) PostCSS config: Vite must NOT search parent folders for
    // postcss.config.mjs — a stray file there (e.g. D:\Projects\postcss.config.mjs)
    // otherwise breaks `npm run build` with "Invalid PostCSS Plugin".
    postcss: {},
  },
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: true, ws: true },
      '/ws': { target: 'ws://localhost:8000', ws: true },
    },
  },
})
