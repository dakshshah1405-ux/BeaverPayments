import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// /api is forwarded to the FastAPI server, so the browser talks to one origin.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': { target: process.env.API_URL ?? 'http://localhost:8000', changeOrigin: true } },
  },
})
