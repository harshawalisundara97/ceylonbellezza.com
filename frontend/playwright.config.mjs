// Needs an empty local database that `alembic upgrade head` and scripts/seed_demo_data.py have filled,
// a build (`npm run build`), and the backend's Python first on the PATH. See the "browser" job in CI.
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  workers: 1,
  forbidOnly: Boolean(process.env.CI),
  reporter: process.env.CI ? [["list"], ["github"]] : "list",
  use: { baseURL: "http://localhost:3000", trace: "retain-on-failure" },
  webServer: [
    { command: "python -m uvicorn app.main:app --port 8000", cwd: "../backend", url: "http://localhost:8000/health", timeout: 30_000 },
    // The draft languages, so that the switch can be tried before a translation is reviewed.
    { command: "npm start", env: { DRAFT_LANGUAGES: "1" }, url: "http://localhost:3000/admin/login", timeout: 30_000 },
  ],
});
