import { defineConfig } from 'vite'
import tailwindcss from '@tailwindcss/vite'

const testing = process.env.OPSDESK_E2E === '1'

export default defineConfig({
  plugins: [tailwindcss()],
  server: {
    host: testing ? 'localhost' : '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': testing ? 'http://127.0.0.1:5001' : 'http://127.0.0.1:5000',
    },
  },
})
