import config from "./playwright.config";
export default {
  ...config, use: { ...config.use, baseURL: "http://localhost:13002" },
  projects: config.projects?.map((p) => ({ ...p, use: { ...p.use, channel: "chrome" } })),
  webServer: [
    { command: "node tests/e2e/start-backend-cull-check.mjs", url: "http://localhost:18082/health/ready", timeout: 120_000 },
    { command: "node node_modules/next/dist/bin/next build && node node_modules/next/dist/bin/next start --port 13002", url: "http://localhost:13002/login", timeout: 300_000,
      env: { API_INTERNAL_URL: "http://localhost:18082" } },
  ],
};
