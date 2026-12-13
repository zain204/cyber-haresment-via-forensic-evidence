import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

const documentPolicy = [
  "default-src 'self'",
  "base-uri 'none'",
  "object-src 'none'",
  "script-src 'self'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:",
  "connect-src 'self'",
  "form-action 'self'",
].join('; ')

export default defineConfig(({ mode }) => {
  const target = loadEnv(mode, '.', 'CHFS_').CHFS_DEV_API_TARGET ?? 'http://127.0.0.1:8000'

  return {
    plugins: [react(), {
      name: 'document-content-security-policy',
      apply: 'build',
      transformIndexHtml() {
        return [{
          tag: 'meta',
          attrs: { 'http-equiv': 'Content-Security-Policy', content: documentPolicy },
          injectTo: 'head-prepend',
        }]
      },
    }],
    server: { proxy: { '/api': { target } } },
  }
})
