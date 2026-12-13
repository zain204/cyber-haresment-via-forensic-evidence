import { defineConfig } from '@playwright/test'

const previewUrl = 'http://localhost:5173'

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  use: {
    baseURL: previewUrl,
    channel: 'chrome',
  },
  webServer: {
    command: 'npm run dev -- --host localhost --port 5173 --strictPort',
    url: previewUrl,
    reuseExistingServer: true,
  },
})
