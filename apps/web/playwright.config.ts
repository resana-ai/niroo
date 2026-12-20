import { defineConfig, devices } from "@playwright/test";

const executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || undefined;
const chromium = { launchOptions: { executablePath } };

export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  expect: {
    timeout: 20_000,
    toHaveScreenshot: { maxDiffPixelRatio: 0.01, animations: "disabled", caret: "hide" },
  },
  snapshotPathTemplate: "{testDir}/__screenshots__/{arg}{ext}",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: process.env.CI
    ? [["list"], ["html", { open: "never" }], ["github"]]
    : [["list"], ["html", { open: "never" }]],
  outputDir: "test-results",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:8080",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    timezoneId: "Asia/Tehran",
    contextOptions: { reducedMotion: "reduce" },
  },
  projects: [
    {
      name: "desktop",
      testIgnore: /demo|seed|visual/,
      use: { ...devices["Desktop Chrome"], ...chromium, locale: "en-US" },
    },
    {
      name: "mobile",
      testIgnore: /journey|demo|seed|visual/,
      use: { ...devices["Pixel 7"], ...chromium, locale: "en-US" },
    },
    {
      name: "visual",
      testMatch: /visual\.spec\.ts/,
      use: { ...devices["Desktop Chrome"], locale: "en-US" },
    },
    {
      name: "seed",
      testMatch: /seed\.spec\.ts/,
      use: { ...devices["Desktop Chrome"], ...chromium, locale: "en-US" },
    },
    {
      name: "demo",
      testMatch: /demo\.spec\.ts/,
      use: { ...devices["Desktop Chrome"], ...chromium, locale: "en-US" },
    },
  ],
});
