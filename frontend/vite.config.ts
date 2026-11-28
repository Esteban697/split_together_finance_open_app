import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // Local `npm run dev` talks to the API started on :8000.
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
