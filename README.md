# Todo app

The agreed plan is in `docs/todo-app-spec.md`. Current state: **phase 4 (complete app)**.

## Set up on Ubuntu (once)

Run one block at a time and check for errors.

### 1. Tools and PostgreSQL 18

```bash
sudo apt update
sudo apt install -y git curl unzip openssl postgresql-common
sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh
sudo apt update
sudo apt install -y postgresql-18
pg_lsclusters
```

`pg_lsclusters` should show version 18, `online`. Note its port. If it is not
5432 (another PostgreSQL is installed), use that port in `.env`, and add
`-p PORT` after `psql` in step 3.

### 2. uv (manages Python)

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Close the terminal and open a new one.

### 3. Database and users

Make two different passwords and keep them for step 5:

```bash
openssl rand -hex 24
openssl rand -hex 24
```

Then, from the `backend` folder, create the databases and users (run once):

```bash
sudo -u postgres psql -f - < scripts/setup_db.sql
```

Set the two passwords. Each command asks for the password twice:

```bash
sudo -u postgres psql -c '\password todo_owner'
sudo -u postgres psql -c '\password todo_app'
```

### 4. Python environment

```bash
uv venv --seed --python 3.14
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
```

### 5. Settings

```bash
cp .env.example .env
chmod 600 .env
nano .env
```

Replace each `CHANGE_ME` with the password of the user named on that line.

### 6. Create the tables and check them

```bash
alembic upgrade head
pytest
```

All tests should pass.

## Run the backend

```bash
cd backend
source .venv/bin/activate
alembic upgrade head
python main.py
```

Stop it with Ctrl+C. API docs: http://127.0.0.1:8000/docs (development only).

## Upgrade an existing setup to phase 2

Run once, from `backend` with the virtual environment active:

```bash
pip install -r requirements.txt -r requirements-dev.txt
sed -n '/(phase 2)/,$p' .env.example >> .env
pytest
```

## Upgrade from phase 2 to phase 3

No new packages or settings. From `backend` with the virtual environment active:

```bash
alembic upgrade head
pytest
```

## Frontend

### Set up once

Install nvm (manages Node):

```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.41.0/install.sh | bash
```

Close the terminal, open a new one, then:

```bash
cd frontend
nvm install        # installs the version in .nvmrc
npm ci             # installs exactly what package-lock.json lists
cp .env.example .env
```

### Run

Terminal 1:

```bash
cd backend
source .venv/bin/activate
alembic upgrade head
python main.py
```

Terminal 2:

```bash
cd frontend
npm start
```

Open http://127.0.0.1:5173

### Test

```bash
cd frontend
npm run typecheck
npm test
```

End-to-end test (needs the backend's `.venv` and `.env`; uses `todo_test`):

```bash
npx playwright install --with-deps chromium   # once, asks for your sudo password
npm run test:e2e
```

## Backups

See `ops/backup/README.md`.

## Nginx

Serves the built page and forwards `/api` to the backend, at `http://todo.localhost:8080`. Guide: `docs/05-nginx.md`. Short version, after adding `TRUSTED_PROXY_IPS=127.0.0.1` and `http://todo.localhost:8080` (in `ALLOWED_ORIGINS`) to `backend/.env`:

```bash
sudo bash ops/nginx/install.sh      # once, and after changing ops/nginx files
ops/nginx/deploy-frontend.sh        # after every frontend change (no sudo)
ops/nginx/smoke-test.sh             # with the backend running
```

## Every new terminal

```bash
cd backend
source .venv/bin/activate
```

## Save your work in Git

From the project folder:

```bash
git init -b main
git add .
git status        # .env must NOT be listed
git commit -m "Phase 1: database"
```
