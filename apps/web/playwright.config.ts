import { defineConfig } from "@playwright/test";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

// Each test run gets a fresh database; the API serves the built app from apps/web/dist.
const db = join(tmpdir(), `gigbid-e2e-${Date.now()}.db`);
const root = resolve(process.cwd(), "../..");
const python = process.env.PYTHON
  ?? (process.platform === "win32" ? `"${join(root, ".venv", "Scripts", "python.exe")}"` : join(root, ".venv", "bin", "python"));

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 45_000,
  fullyParallel: false,
  workers: 1,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: "http://127.0.0.1:8765",
    channel: process.env.PW_CHANNEL ?? "chrome",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  webServer: {
    command: `${python} -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8765`,
    cwd: root,
    url: "http://127.0.0.1:8765/health",
    reuseExistingServer: process.env.PW_REUSE === "1",
    gracefulShutdown: { signal: "SIGTERM", timeout: 3000 },
    timeout: 60_000,
    env: { GIGBID_DB_PATH: db, GIGBID_DISABLE_LLM: "1", APP_SECRET_KEY: "e2e", REVIEWER_PASSWORD: "gigbid-review" },
  },
});
