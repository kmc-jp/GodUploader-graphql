import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, devices } from "@playwright/test";

const e2eDir = path.dirname(fileURLToPath(import.meta.url));
const tmpDir = path.join(e2eDir, ".tmp");

// 開発用の環境 (API: 5000, フロント: 5173) とぶつからないポートを使う
const MOCK_HTTP_ADDR = process.env.E2E_MOCK_HTTP_ADDR ?? "127.0.0.1:18080";
const MOCK_TLS_ADDR = process.env.E2E_MOCK_TLS_ADDR ?? "127.0.0.1:18443";
const API_PORT = process.env.E2E_API_PORT ?? "15000";
const FRONT_PORT = process.env.E2E_FRONT_PORT ?? "15173";

const MOCK_URL = `http://${MOCK_HTTP_ADDR}`;
const FRONT_URL = `http://localhost:${FRONT_PORT}`;
const MOCK_CA_FILE = path.join(tmpDir, "mockserver-ca.pem");

process.env.E2E_MOCK_URL = MOCK_URL;

export default defineConfig({
  testDir: "./tests",
  // テストデータはユニークな名前で分離しているが、SQLiteへの同時書き込みを避けるため直列に実行する
  fullyParallel: false,
  workers: 1,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  use: {
    baseURL: FRONT_URL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    locale: "ja-JP",
    timezoneId: "Asia/Tokyo",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  // モックサーバー → API → フロントの順に起動する
  webServer: [
    {
      name: "mockserver",
      command: `go run . -addr ${MOCK_HTTP_ADDR} -tls-addr ${MOCK_TLS_ADDR} -tls-cert-out ${MOCK_CA_FILE} -public-url ${MOCK_URL}`,
      cwd: path.join(e2eDir, "mockserver"),
      url: `${MOCK_URL}/healthz`,
      reuseExistingServer: false,
      timeout: 120_000,
      stdout: "ignore",
      stderr: "pipe",
    },
    {
      name: "api",
      command: "./scripts/start-api.sh",
      cwd: e2eDir,
      url: `http://127.0.0.1:${API_PORT}/api/ping`,
      reuseExistingServer: false,
      timeout: 120_000,
      stdout: "ignore",
      stderr: "pipe",
      env: {
        E2E_TMP_DIR: tmpDir,
        E2E_API_PORT: API_PORT,
        E2E_FRONT_URL: FRONT_URL,
        E2E_MOCK_URL: MOCK_URL,
        E2E_MOCK_TLS_HOST: MOCK_TLS_ADDR,
        E2E_MOCK_CA_FILE: MOCK_CA_FILE,
      },
    },
    {
      name: "front",
      command: `npx vite --port ${FRONT_PORT} --strictPort`,
      cwd: path.join(e2eDir, "../front"),
      url: FRONT_URL,
      reuseExistingServer: false,
      timeout: 120_000,
      stdout: "ignore",
      stderr: "pipe",
      env: {
        VITE_BASENAME: FRONT_URL,
        API_PROXY_TARGET: `http://127.0.0.1:${API_PORT}`,
      },
    },
  ],
});
