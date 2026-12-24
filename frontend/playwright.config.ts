import { defineConfig } from "@playwright/test";

const chromeExecutable = "C:/Program Files/Google/Chrome/Application/chrome.exe";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:5174",
    browserName: "chromium",
    channel: undefined,
    launchOptions: { executablePath: chromeExecutable },
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command:
        "powershell -NoProfile -ExecutionPolicy Bypass -File ../scripts/start_e2e_backend.ps1",
      url: "http://127.0.0.1:8001/health/ready",
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: "set VITE_API_BASE_URL=http://127.0.0.1:8001&& npm run dev -- --port 5174",
      url: "http://127.0.0.1:5174",
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
