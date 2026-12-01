import { defineConfig } from '@playwright/test'

// System tests (TS-01 .. TS-07) against the running app.
// Start the API (port 8000) and the web app (port 5173) first; global-setup reseeds the database.
// Locally this uses the installed Microsoft Edge (no browser download). In GitHub Actions (CI=true)
// it uses Playwright's Chromium on Linux.
export default defineConfig({
  testDir: './tests',
  globalSetup: './global-setup.ts',
  workers: 1,
  retries: 1, // Edge occasionally drops the browser between tests on Windows
  fullyParallel: false,
  timeout: 90_000,
  reporter: [['list']],
  use: {
    baseURL: process.env.WEB_URL ?? 'http://localhost:5173',
    channel: process.env.CI ? undefined : 'msedge',
    viewport: { width: 1280, height: 860 },
    acceptDownloads: true,
    screenshot: 'only-on-failure',
  },
})
