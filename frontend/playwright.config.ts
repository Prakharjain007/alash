import { defineConfig, devices } from "@playwright/test";

const apiPort = Number(process.env.E2E_API_PORT ?? 8001);
const webPort = Number(process.env.E2E_WEB_PORT ?? 3001);
const apiUrl = "http://127.0.0.1:" + apiPort;
const webUrl = "http://localhost:" + webPort;

// End-to-end tests run a production build against an isolated API and database.
export default defineConfig({
  testDir: "tests/e2e",
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  timeout: 60_000,
  expect: { timeout: 10_000 },
  use: {
    baseURL: webUrl,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    locale: "en-IN",
    timezoneId: "Asia/Kolkata",
  },
  projects: [
    {
      name: "desktop",
      use: { ...devices["Desktop Chrome"] },
      testIgnore: /mobile\.spec\.ts|cull-roundtrip-local\.spec\.ts/,
    },
    { name: "mobile", use: { ...devices["Pixel 7"] }, testMatch: /mobile\.spec\.ts/ },
  ],
  webServer: [
    {
      command: "node tests/e2e/start-backend.mjs",
      url: apiUrl + "/health/ready",
      timeout: 120_000,
      reuseExistingServer: false,
    },
    {
      command: "npx next build && npx next start --port " + webPort,
      url: webUrl + "/login",
      timeout: 300_000,
      reuseExistingServer: false,
      env: { API_INTERNAL_URL: apiUrl },
    },
  ],
});
