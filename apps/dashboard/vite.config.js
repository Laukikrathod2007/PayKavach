import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Production build is served by the engine at /dashboard/ (see Dockerfile).
export default defineConfig(({ command }) => ({
  plugins: [react()],
  base: command === 'build' ? '/dashboard/' : '/',
  server: {
    port: 3000,
    open: true,
    proxy: {
      // Guardian API (services/guardian) — multi-agent scoring, TruGen, Vapi
      '/guardian': {
        target: process.env.GUARDIAN_API_URL || 'http://127.0.0.1:8001',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/guardian/, ''),
      },
      // Ecosystem risk engine (services/engine) — registry, mule forensics
      '/api/ecosystem': {
        target: process.env.ECOSYSTEM_API_URL || 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
}))
