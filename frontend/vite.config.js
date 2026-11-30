import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
// Dev: proxy /api to the local backend (uvicorn on 8000 or the container on 8010)
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': process.env.IWAMIS_API || 'http://localhost:8010' } },
})
