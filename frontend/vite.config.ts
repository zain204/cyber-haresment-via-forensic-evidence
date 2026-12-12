import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const target = loadEnv(mode, '.', 'CHFS_').CHFS_DEV_API_TARGET ?? 'http://127.0.0.1:8000'

  return {
    plugins: [react()],
    server: { proxy: { '/api': { target } } },
  }
})
