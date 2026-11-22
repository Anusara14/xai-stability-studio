import { defineConfig, devices } from "@playwright/test"

/** End-to-end against a real API on a throwaway data folder and a production build (ports 3100/8100,
 * so a dev session on 3000/8000 is left alone). */
const API = "http://localhost:8100"
const WEB = "http://localhost:3100"

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 60_000,
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: WEB, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command:
        "node -e \"require('fs').rmSync('tests/e2e/.data',{recursive:true,force:true})\" && uv run --project .. uvicorn app.main:app --app-dir ../backend --port 8100",
      url: `${API}/api/health`,
      timeout: 120_000,
      reuseExistingServer: false,
      env: { XSS_DATA_DIR: "tests/e2e/.data", XSS_CORS_ORIGINS: WEB, XSS_RATE_LIMIT: "600" },
    },
    {
      command: "npm run build && npx next start -p 3100",
      url: WEB,
      timeout: 300_000,
      reuseExistingServer: false,
      env: { NEXT_PUBLIC_API_URL: API, NEXT_DIST_DIR: ".next-e2e" },
    },
  ],
})
