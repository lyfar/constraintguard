import { defineConfig, devices } from "@playwright/test";

const PORT = 4318;
const externalBaseURL = process.env.CONSTRAINTGUARD_E2E_BASE_URL;
const baseURL = externalBaseURL || `http://localhost:${PORT}`;

export default defineConfig({
  testDir: "./tests/e2e",
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: 0,
  workers: 1,
  reporter: [["list"], ["html", { open: "never", outputFolder: "playwright-report" }]],
  timeout: 30_000,
  use: {
    baseURL,
    trace: "off",
    viewport: { width: 1440, height: 900 },
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: externalBaseURL
    ? undefined
    : {
        // Rebuild then serve the production files with cacheable local responses.
        // The cache behavior is required by the true-offline no-egress rerun gate.
        command: `bun run --no-install build && python3 -m http.server ${PORT} --bind 127.0.0.1 --directory dist`,
        url: baseURL,
        reuseExistingServer: false,
        timeout: 120_000,
      },
});
