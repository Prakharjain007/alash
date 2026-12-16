// Starts an isolated API and database for end-to-end tests.
import { spawn, spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { fileURLToPath } from "node:url";

const backend = fileURLToPath(new URL("../../../backend", import.meta.url));
const apiPort = String(Number(process.env.E2E_API_PORT ?? 8001));
const webUrl = "http://localhost:" + Number(process.env.E2E_WEB_PORT ?? 3001);
const env = {
  ...process.env,
  ENV: "development",
  DATABASE_URL: process.env.E2E_DATABASE_URL ?? "postgresql+asyncpg://studio@localhost:5433/studio_e2e",
  SECRET_KEY: randomBytes(32).toString("hex"),
  FRONTEND_URL: webUrl,
  API_PUBLIC_URL: webUrl,
  CORS_ORIGINS: JSON.stringify([webUrl]),
  COOKIE_SECURE: "false",
  EMAIL_PROVIDER: "console",
  SMS_PROVIDER: "console",
  STORAGE_PROVIDER: "local",
  STORAGE_LOCAL_DIR: ".local/e2e-storage",
  JOBS_EAGER: "true",
  JOBS_EAGER_BACKGROUND: "false",
  STORAGE_LOCAL_UPLOAD_URL: "",
  FACE_PROVIDER: "mock",
  // Photos upload straight to the studio's Drive: an in-memory Drive stands in (connectFakeDrive).
  DRIVE_FAKE: "true",
  // The suite signs up more studios than the hourly per-address limit allows; the limits have
  // their own backend tests.
  RATE_LIMIT_ENABLED: "false",
  FACE_MODEL_VERSION: "mock-v1",
  FACE_THRESHOLD_SURE: "0.45",
  FACE_THRESHOLD_MAYBE: "0.33",
  WHATSAPP_PROVIDER: "console",
  // Hermetic: ignore any real third-party keys in backend/.env (Razorpay, Google, Resend, WhatsApp).
  RAZORPAY_KEY_ID: "",
  RAZORPAY_KEY_SECRET: "",
  RAZORPAY_WEBHOOK_SECRET: "",
  GOOGLE_CLIENT_ID: "",
  GOOGLE_CLIENT_SECRET: "",
  GOOGLE_API_KEY: "",
  RESEND_API_KEY: "",
  WHATSAPP_TOKEN: "",
  LOG_JSON: "false",
  LOG_LEVEL: "WARNING",
};

const reset = spawnSync("uv", ["run", "python", "scripts/reset_db.py"], {
  cwd: backend,
  env,
  stdio: "inherit",
  shell: true,
});
if (reset.status !== 0) process.exit(reset.status ?? 1);

const server = spawn("uv", ["run", "uvicorn", "app.main:app", "--port", apiPort], {
  cwd: backend,
  env,
  stdio: "inherit",
  shell: true,
});
const stop = () => server.kill();
process.on("SIGINT", stop);
process.on("SIGTERM", stop);
server.on("exit", (code) => process.exit(code ?? 0));
