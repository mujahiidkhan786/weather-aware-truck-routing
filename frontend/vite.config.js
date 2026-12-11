import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  envDir: '..', // single project-root .env; only VITE_* variables are exposed to the browser
  plugins: [react(), tailwindcss()],
  server: { port: 5173 },
  build: {
    chunkSizeWarningLimit: 700, // recharts is the largest chunk; Leaflet loads lazily with the map
    rollupOptions: {
      output: {
        manualChunks: {
          leaflet: ['leaflet'],
          charts: ['recharts'],
        },
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/test/setup.js',
    css: false,
    env: { VITE_GEOAPIFY_API_KEY: '' }, // tests never depend on (or leak) the real key in the root .env
  },
})
