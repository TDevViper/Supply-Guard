import fs from 'node:fs'
import { defineConfig } from '@playwright/test'

const hasSystemChrome = fs.existsSync('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  retries: 0,
  use: {
    baseURL: 'http://localhost:3000',
    headless: true,
    ...(hasSystemChrome && !process.env.CI ? { channel: 'chrome' } : {}),
  },
  webServer: [
    {
      command: '../backend/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000',
      cwd: '../backend',
      url: 'http://127.0.0.1:8000/api/status',
      reuseExistingServer: true,
      timeout: 20_000,
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 3000',
      url: 'http://localhost:3000/',
      reuseExistingServer: true,
      timeout: 20_000,
    },
  ],
})
