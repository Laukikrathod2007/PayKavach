import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Production build is served by the engine at /universe/.
export default defineConfig(({ command }) => ({
  plugins: [react()],
  base: command === 'build' ? '/universe/' : '/',
}))
