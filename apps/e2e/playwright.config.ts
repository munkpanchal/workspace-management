import { defineConfig } from "@playwright/test";

// Runs against the compose stack (Nginx serves the built app and proxies /api), so it covers
// what a user gets, including the proxy. Start it first:
//   docker compose --env-file .env -f infra/compose.yaml up -d --build
// E2E_BASE_URL points elsewhere; E2E_CHANNEL=chrome uses an installed Chrome instead of the
// bundled Chromium (CI installs that with `playwright install --with-deps chromium`).
export default defineConfig({
  testDir: "./tests",
  timeout: 90_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env["E2E_BASE_URL"] ?? "http://localhost:8080",
    channel: process.env["E2E_CHANNEL"] || undefined,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
});
