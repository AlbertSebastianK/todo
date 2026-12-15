// End-to-end test: real browser, real frontend, real backend, TEST database.
//
// Normal mode:  starts its own backend (:8001, test database) and frontend (:5174).
// Nginx mode:   E2E_BASE_URL=http://todo.localhost:8080 npm run e2e
//               tests the app you already run behind Nginx. It starts nothing and
//               uses the REAL database: it creates one user "e2e_<number>" there.
import { defineConfig } from "@playwright/test";

const EXTERNAL = process.env.E2E_BASE_URL;

// Own ports, so it never touches the app you are running.
const API = "http://127.0.0.1:8001";
const WEB = "http://127.0.0.1:5174";

export default defineConfig({
  testDir: "e2e",
  use: { baseURL: EXTERNAL ?? WEB },
  webServer: EXTERNAL
    ? undefined
    : [
        {
          command: ".venv/bin/python -m tests.e2e_server",
          cwd: "../backend",
          env: { PORT: "8001", ALLOWED_ORIGINS: WEB },
          url: `${API}/api/v1/health/ready`,
        },
        {
          command: "npm start",
          env: {
            FRONTEND_HOST: "127.0.0.1",
            FRONTEND_PORT: "5174",
            BACKEND_URL: API,
          },
          url: WEB,
        },
      ],
});
