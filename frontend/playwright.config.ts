// End-to-end test: real browser, real frontend, real backend, TEST database.
import { defineConfig } from '@playwright/test'

// Own ports, so it never touches the app you are running.
const API = 'http://127.0.0.1:8001'
const WEB = 'http://127.0.0.1:5174'

export default defineConfig({
  testDir: 'e2e',
  use: { baseURL: WEB },
  webServer: [
    {
      command: '.venv/bin/python -m tests.e2e_server',
      cwd: '../backend',
      env: { PORT: '8001', ALLOWED_ORIGINS: WEB },
      url: `${API}/api/v1/health/ready`,
    },
    {
      command: 'npm start',
      env: { FRONTEND_HOST: '127.0.0.1', FRONTEND_PORT: '5174', BACKEND_URL: API },
      url: WEB,
    },
  ],
})
