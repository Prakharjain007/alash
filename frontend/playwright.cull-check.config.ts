import { devices, type PlaywrightTestConfig } from "@playwright/test";

import config from "./playwright.config";

const cullCheck: PlaywrightTestConfig = {
  ...config,
  // Only the desktop Cull round trip; it needs the Cull app's Python, so the main run skips it.
  testMatch: /cull-roundtrip-local\.spec\.ts/,
  use: { ...config.use, baseURL: "http://localhost:13002" },
  projects: [{ name: "desktop", use: { ...devices["Desktop Chrome"], channel: "chrome" } }],
  webServer: [
    {
      command: "node tests/e2e/start-backend-cull-check.mjs",
      url: "http://localhost:18082/health/ready",
      timeout: 120_000,
    },
    {
      command:
        "node node_modules/next/dist/bin/next build && node node_modules/next/dist/bin/next start --port 13002",
      url: "http://localhost:13002/login",
      timeout: 300_000,
      env: { API_INTERNAL_URL: "http://localhost:18082" },
    },
  ],
};

export default cullCheck;
