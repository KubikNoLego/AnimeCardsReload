import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    host: true, // слушать 0.0.0.0 — чтобы было видно с телефона в той же Wi-Fi сети
    port: 5173,
  },
})
