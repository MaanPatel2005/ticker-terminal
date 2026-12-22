/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // Forward /api/* to the FastAPI backend so the browser only talks to one origin.
    proxy: {
      // ws: true also forwards the live-updates WebSocket (/api/ws).
      // API_PROXY_TARGET lets the end-to-end tests point at their own backend.
      '/api': { target: process.env.API_PROXY_TARGET ?? 'http://localhost:8000', ws: true },
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
  },
})
