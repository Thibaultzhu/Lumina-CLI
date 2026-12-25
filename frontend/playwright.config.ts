import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: 60000,
  use: {
    locale: "en-US",
    baseURL: "http://127.0.0.1:" + (process.env.WEB_PORT || 3000),
    channel: process.env.BROWSER || "chrome",
    viewport: { width: 1440, height: 960 },
    trace: "off",
    video: "off",
  },
});
