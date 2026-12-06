import { defineConfig, devices } from "@playwright/test";

// End-to-end tests run a production build against an isolated API (port 8001, studio_e2e DB).
export default defineConfig({
  testDir: "tests/e2e",
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  timeout: 60_000,
  expect: { timeout: 10_000 },
  use: {
    baseURL: "http://localhost:3001",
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
      url: "http://localhost:8001/health/ready",
      timeout: 120_000,
      reuseExistingServer: false,
    },
    {
      command: "npx next build && npx next start --port 3001",
      url: "http://localhost:3001/login",
      timeout: 300_000,
      reuseExistingServer: false,
      env: { API_INTERNAL_URL: "http://localhost:8001" },
    },
  ],
});
