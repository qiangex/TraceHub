import { defineConfig, devices } from '@playwright/test';
import { getE2EPort } from './build/config/server';

const webPort = getE2EPort();
const baseURL = `http://127.0.0.1:${webPort}`;

export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  timeout: 30_000,
  expect: {
    timeout: 5_000
  },
  reporter: 'list',
  outputDir: './test-results',
  use: {
    baseURL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure'
  },
  projects: [
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        viewport: {
          width: 1440,
          height: 1000
        }
      }
    }
  ],
  webServer: {
    command: `pnpm icons:offline && pnpm exec vp dev --mode test --port ${webPort} --strictPort`,
    url: baseURL,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
    env: {
      PLAYWRIGHT_TEST: '1',
      VITE_PORT: String(webPort)
    }
  }
});
