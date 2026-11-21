import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'
import { defineConfig } from 'vite'

// The API runs separately in development; in production FastAPI serves this app.
// API_PROXY_TARGET points the dev server at another API, e.g. http://127.0.0.1:8010.
const api = process.env.API_PROXY_TARGET || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(__dirname, './src') } },
  server: {
    port: 5173,
    proxy: {
      '/api': { target: api, changeOrigin: true },
      // Map tiles, label fonts and icons, served by the API from geo/.
      '/geo': { target: api, changeOrigin: true },
    },
  },
})
