import { defineConfig, devices } from "@playwright/test";
// Error-page accessibility snapshots can include entered form values.
process.env.PLAYWRIGHT_NO_COPY_PROMPT = "1";

const baseURL = process.env.UI_BASE_URL || "http://127.0.0.1:5173";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  timeout: 45000,
  expect: { timeout: 10000 },
  reporter: [["list"]],
  use: {
    baseURL,
    trace: "off",
    screenshot: "off",
    video: "off",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  ...(process.env.UI_BASE_URL
    ? {}
    : {
        webServer: {
          command: "node node_modules/vite/bin/vite.js --host 127.0.0.1",
          url: "http://127.0.0.1:5173",
          reuseExistingServer: !process.env.CI,
        },
      }),
});
