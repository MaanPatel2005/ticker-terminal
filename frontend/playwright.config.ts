import { defineConfig, devices } from '@playwright/test'

// End-to-end tests click through the real app in a browser. The API runs with
// made-up market data (DATA_PROVIDER=fake) and a throwaway database, so the
// tests never depend on Yahoo or touch your own account.
const API_PORT = 8765
const WEB_PORT = 5199

export default defineConfig({
  testDir: './e2e',
  testMatch: /.*\.e2e\.ts/,
  // The flows share one backend and account, so run them one at a time.
  workers: 1,
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  forbidOnly: !!process.env.CI,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: `http://127.0.0.1:${WEB_PORT}`,
    trace: 'retain-on-failure',
    timezoneId: 'America/New_York',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: './e2e/start-backend.sh',
      env: { E2E_API_PORT: String(API_PORT) },
      url: `http://127.0.0.1:${API_PORT}/api/health`,
      timeout: 60_000,
      reuseExistingServer: false,
    },
    {
      command: `npx vite --port ${WEB_PORT} --strictPort --host 127.0.0.1 --bypass-lock`,
      // --bypass-lock: run beside a normal dev server (this one uses its own port).
      env: { API_PROXY_TARGET: `http://127.0.0.1:${API_PORT}` },
      url: `http://127.0.0.1:${WEB_PORT}`,
      timeout: 60_000,
      reuseExistingServer: false,
    },
  ],
})
