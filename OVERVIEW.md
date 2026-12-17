# Guide 1: What this project is and how it works

## 1. What this project is

A small website where people register, log in and keep a list of todos. Each todo has a date, a time and a description, and can be marked done or deleted. Each person sees only their own todos.

**The app is small on purpose.** It is not the goal. The goal is to have a real, complete, secure system to learn DevOps on, with every piece built by hand so that nothing is magic:

- a database with separate users for separate jobs,
- a backend that protects the data,
- a frontend that talks to the backend,
- a web server (Nginx) in front of it all,
- an automatic backup job,
- logs, tests, scripts and settings kept out of the code.

**DevOps** means caring about the whole life of software, not only writing it: setting it up, running it, watching it, securing it, backing it up and updating it, preferably with repeatable scripts instead of clicking around. This project exists so that you can see each of those jobs on something you understand completely, before meeting Docker, CI/CD and cloud tools, which are the same jobs automated.

### Where to read what

| You want to... | Read |
|---|---|
| Set up and run the database, backend and frontend | `README.md` in the project root |
| Set up and run **Nginx and the backups** | `ops/README.md` |

**This file does not contain setup commands.** To run the project, follow `README.md` (database, backend, frontend) and then `ops/README.md` (Nginx, backups). Come back here to understand what you are running.

### What you need to know

Nothing, to read this file. Every term is explained when it first appears, and section 7 collects the important ones.

## 2. The pieces, in brief

### 2.1 Backend

A Python program (FastAPI, run by the server program uvicorn) that listens on `127.0.0.1:8000`. It is the **only** thing that talks to the database. It offers an **API**: a fixed list of requests it understands (`POST /api/v1/auth/login`, `GET /api/v1/todos`, and so on), answered in JSON.

It is organised in layers, each with one job:

| Layer | Folder | Job |
|---|---|---|
| Routes | `app/api/` | Receive a request, call a service, return the answer |
| Services | `app/services/` | The rules ("a wrong password fails", "register hashes the password") |
| Repositories | `app/repositories/` | The only code that writes database queries |
| Models | `app/models/` | Python classes that describe the tables |
| Schemas | `app/schemas/` | The shape of requests and responses; validation |
| Core | `app/core/` | Settings, password hashing, middleware, errors, logging, rate limiter |

What it guarantees:

- Passwords are stored only as **Argon2id hashes**, never as text.
- Login creates a **session**: a random token is given to the browser in a cookie, and only a fingerprint (SHA-256) of it is stored.
- Every request to change data must come from an allowed **origin**, be JSON and be small.
- Login and register are **rate limited**.
- Each request is **one database transaction**: all of it is saved, or none of it.
- Every request writes one JSON log line with a request id.
- All settings come from `backend/.env`; a missing one stops the start instead of guessing.

Depth: Guide 2.

### 2.2 Database

PostgreSQL 18, running as a system service on port 5432. Two databases: `todo` (real) and `todo_test` (tests only). Three tables: `users`, `sessions`, `todos`. The structure is created and changed only by **Alembic migrations** (versioned scripts), never by hand and never by the app at start-up.

The database does not just trust the backend. It has its own rules (**constraints**: a description cannot be blank or over 500 characters, a username must match a pattern, a password hash must start with `$argon2id$`), and it has **separate users with only the rights they need**:

| Database user | Used by | May do |
|---|---|---|
| `postgres` | You, for one-time setup only | Everything |
| `todo_owner` | Alembic (migrations) | Create and change tables |
| `todo_app` | The running backend | Read and write rows in the three tables; **cannot drop or alter anything** |
| `todo_backup` | The backup job | Read only |

This is **least privilege**: if the backend were ever tricked into running bad SQL, it still could not delete a table.

Depth: Guide 2.

### 2.3 Frontend

A **React** page written in **TypeScript** and built with **Vite**. The browser downloads it once, and from then on it runs *in the browser* and shows the login screen or the todo list, talking to the backend through the API. It is called a **single-page application**: there is one HTML file, and React changes what is shown.

The code that talks to the server is in one file (`src/api/client.ts`), always using relative addresses such as `/api/v1/auth/login`. That detail matters a lot in sections 4 and 5: it is why the same code works unchanged with Vite or with Nginx.

The frontend is **never trusted**: anyone can change what runs in their own browser. Its checks are only for friendly feedback; the backend and database check everything again.

Depth: Guide 3.

### 2.4 Nginx (in brief)

Nginx is a **web server** that sits in front of everything and is the only door visitors use. It:

- serves the built page files (`index.html`, JavaScript, CSS) directly from disk,
- forwards anything starting with `/api/` to the backend (it is a **reverse proxy**),
- limits login and register attempts, rejects oversized or slow requests and requests for the wrong host name,
- adds security headers (including a strict Content Security Policy),
- writes its own JSON access log with a request id shared with the backend log.

It listens on `127.0.0.1:8080` and answers only for the name `todo.localhost`. At this stage it speaks plain HTTP; HTTPS is the next stage.

Setup and operation: `ops/README.md`. Depth: Guide 5.

### 2.5 The backup job

A small system of scripts run by **cron** (the Linux scheduler). Every hour cron starts `todo-backup`, which does nothing if a backup from today exists; otherwise it dumps the `todo` database with `pg_dump`, **checks that the dump can be read**, and only then keeps it. It runs as its own Ubuntu user `todo_backup` (no login, no home folder, no password), which connects to PostgreSQL as the read-only database user of the same name, using the local socket.

It keeps the last 7 daily backups and 4 weekly ones, removes old ones only after a new one succeeded, writes a log that **logrotate** keeps small, and comes with `todo-restore-test` (restores into a throwaway database to prove the backup works) and `todo-restore` (the real restore, which keeps the old database renamed).

A backup you have never restored is only a hope; the restore test turns it into a fact.

Setup and operation: `ops/README.md`. Depth: Guide 4.

## 3. Architecture

### 3.1 Everything at once

```text
                           YOUR LAPTOP (Ubuntu)
 +-------------------------------------------------------------------------+
 |                                                                         |
 |   +---------+        http://todo.localhost:8080                         |
 |   | Browser |------------------------------+                            |
 |   | (React  |                              v                            |
 |   |  runs   |            +-------------------------------------+        |
 |   |  here)  |            |  NGINX   127.0.0.1:8080             |        |
 |   +---------+            |  runs as root + www-data (workers)  |        |
 |        ^                 |                                     |        |
 |        |                 |  /          -> index.html           |        |
 |        |  page files     |  /assets/*  -> JS / CSS             |        |
 |        +-----------------|                  ^                  |        |
 |                          |                  |                  |        |
 |                          |   /var/www/todo/current -> releases/|        |
 |                          |   (root-owned copy of frontend/dist)|        |
 |                          |                                     |        |
 |                          |  /api/*  -- rate limit, headers --+ |        |
 |                          +-----------------------------------|-+        |
 |                                                              v          |
 |                          +-------------------------------------+        |
 |                          |  BACKEND  FastAPI + uvicorn         |        |
 |                          |  127.0.0.1:8000   (runs as you)     |        |
 |                          |  reads backend/.env                 |        |
 |                          +-----------------|-------------------+        |
 |                                            | SQL, as database user      |
 |                                            | "todo_app"                 |
 |                                            v                            |
 |   +-------------------+         +-------------------------------+       |
 |   |  cron (hourly)    |         |  POSTGRESQL 18  127.0.0.1:5432|       |
 |   |       |           |         |  databases: todo, todo_test   |       |
 |   |       v           | pg_dump |  tables: users, sessions,     |       |
 |   |  todo-backup      |-------->|          todos                |       |
 |   |  Ubuntu user      | (reads  |  roles: postgres, todo_owner, |       |
 |   |  "todo_backup"    |  only,  |         todo_app, todo_backup |       |
 |   +---------|---------+  socket)+-------------------------------+       |
 |             v                                   ^                       |
 |   /var/backups/todo/daily + weekly              | migrations            |
 |   /var/log/todo-backup/ (logrotate)             | as "todo_owner"       |
 |                                          alembic upgrade head           |
 +-------------------------------------------------------------------------+

 Logs:  Nginx   /var/log/nginx/todo.access.log, todo.error.log  (logrotate)
        Backend JSON lines in its terminal
        Backup  /var/log/todo-backup/backup.log                 (logrotate)
```

Read it from the top: the browser only ever talks to Nginx. Nginx answers page requests itself and passes `/api` requests to the backend. Only the backend talks to the database, as a limited user. The backup job is a separate side channel with its own user. Everything listens on `127.0.0.1`, so nothing here can be reached from another computer.

### 3.2 Who is who: people, users and programs

Several different things are called "user". Keep them apart:

| Kind | Examples | Where it lives | What it is for |
|---|---|---|---|
| **App users** | `asha`, `ravi` | Rows in the `users` table | People who register on the website. They see only their own todos |
| **Database users (roles)** | `postgres`, `todo_owner`, `todo_app`, `todo_backup` | Inside PostgreSQL | Decide what SQL each program may run |
| **Ubuntu users** | you, `root`, `www-data`, `postgres`, `todo_backup` | `/etc/passwd` | Decide which files and processes each program may touch |

| Ubuntu user | Runs | Notes |
|---|---|---|
| you | The backend, `npm`, tests, the deploy script | Owns the project folder and `backend/.env` |
| `root` | Nginx master process, the install scripts (`sudo`) | Opens ports, reads config, writes logs |
| `www-data` | Nginx worker processes | Unprivileged: can read published page files, owns nothing else |
| `postgres` | The database server | Owns the data folder |
| `todo_backup` | The backup job | No login, no home folder; can only run the backup scripts and write `/var/backups/todo` |

### 3.3 Ports, services and where things live

| Thing | Address or path | Started by | Starts at boot? |
|---|---|---|---|
| Nginx | `127.0.0.1:8080` | `systemd` | Yes |
| PostgreSQL | `127.0.0.1:5432` | `systemd` | Yes |
| cron (backup) | every hour at minute 17 | `systemd` | Yes |
| Backend | `127.0.0.1:8000` | **You**, with `python3 main.py` | **No** |
| Vite dev server (development only) | `127.0.0.1:5173` | **You**, with `npm start` | No |

| What | Where |
|---|---|
| Source code | `~/Desktop/todo/` (Git) |
| Backend settings and passwords | `backend/.env` (never committed) |
| Published page files | `/var/www/todo/releases/<time>/`, live one = `/var/www/todo/current` |
| Nginx configuration | `/etc/nginx/` (copied from `ops/nginx/` by `install.sh`) |
| Backups | `/var/backups/todo/` |
| Database files | Managed by PostgreSQL |

### 3.4 Two ways to run the frontend

| | Development | "Production-like" (what we now use) |
|---|---|---|
| Address | `http://127.0.0.1:5173` | `http://todo.localhost:8080` |
| Who serves the page | Vite dev server (`npm start`) | Nginx |
| Where the page comes from | Your **source** files, compiled on the fly | A **built** copy in `/var/www/todo/current` |
| Need to run | Vite + backend | Backend only (Nginx is already running) |
| After you edit code | Browser updates by itself | Run `ops/nginx/deploy-frontend.sh` |
| Good for | Writing code | Checking how it behaves for real |

Both stay available. Section 5.1 explains the difference in detail.

## 4. How it works: from typing the address to the login screen

### 4.1 Before anything is typed: what exists

When everything is set up and running:

1. PostgreSQL is running (a system service).
2. Nginx is running (a system service), listening on port 8080 and holding the folder `/var/www/todo/current` ready.
3. The backend is running (you started it), listening on port 8000.
4. In `/var/www/todo/releases/<time>/` there is a **built** copy of the frontend: `index.html` and an `assets` folder with a JavaScript file and a CSS file. The `current` symlink points at the newest such folder.

Important: **the page the user sees does not come from your `frontend/src` folder.** It comes from the *built* copy. The `src` files are the recipe; the `dist` folder (copied to `/var/www`) is the finished meal. The step that turns one into the other is `npm run build`, which `deploy-frontend.sh` runs for you.

What the build does: it compiles TypeScript to JavaScript, bundles all your files and React into one JavaScript file, bundles the CSS, minimises both, and puts a hash of the content into each file name (`index-5UAE8RtY.js`). It also rewrites `index.html` so that it points to those exact files.

### 4.2 The user types `http://todo.localhost:8080` and presses Enter

**Step 1: the name becomes an address.** The browser needs a number, not a name. For any name ending in `.localhost` the answer is built in: `127.0.0.1`, "this computer". Nothing goes to the internet.

**Step 2: the connection.** The browser connects to `127.0.0.1` port 8080. Who listens there? Nginx.

**Step 3: the request.** The browser sends text:

```http
GET / HTTP/1.1
Host: todo.localhost:8080
Accept: text/html,...
```

**Step 4: Nginx chooses a site.** Nginx has two `server` blocks on port 8080. It reads the `Host` header: `todo.localhost` matches our site. (A request that says `Host: 127.0.0.1:8080` would fall to the catch-all and be closed without an answer.)

**Step 5: Nginx chooses a location.** The path is `/`. It matches no `/api/` rule and no `/assets/` rule, so `location /` applies: *try a file with this path, else `index.html`*. The root folder is `/var/www/todo/current`, so Nginx opens `/var/www/todo/current/index.html`. It is a plain file read; no program runs and the backend is not asked.

**Step 6: the answer.** Nginx sends the file with headers:

```http
HTTP/1.1 200 OK
Content-Type: text/html
Cache-Control: no-cache
Content-Security-Policy: default-src 'self'; script-src 'self'; ...
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
```

`no-cache` means "ask me again next time", so a new release is picked up at once. The CSP header tells the browser to run only scripts that come from this same address.

**Step 7: the browser reads `index.html`.** It is tiny:

```html
<head> ... <title>Todo</title>
  <script type="module" crossorigin src="/assets/index-5UAE8RtY.js"></script>
  <link rel="stylesheet" crossorigin href="/assets/index-hNB-vNWB.css">
</head>
<body> <div id="root"></div> </body>
```

There is no login form in it. Only an empty box and two links. The browser now asks Nginx for the JavaScript and the CSS (two more requests, same journey).

**Step 8: the assets.** `/assets/...` matches `location /assets/`: serve the file or 404. Nginx compresses it with gzip (225 kB becomes about 70 kB) and sends `Cache-Control: public, max-age=31536000, immutable`: "keep this for a year". It is safe, because the file name contains the content's hash; a new build has a new name.

**Step 9: React starts.** The browser runs the JavaScript. `main.tsx` finds the empty `root` box and tells React to render `<App />` into it. The screen shows "Loading…".

**Step 10: "am I logged in?"** `App` immediately calls `getMe()`, which sends

```http
GET /api/v1/auth/me HTTP/1.1
Host: todo.localhost:8080
```

The address is relative (`/api/v1...`), so it goes to the *same* place the page came from: Nginx on port 8080. It carries no cookie, because the user has never logged in.

**Step 11: Nginx forwards it.** The path starts with `/api/`, so `location /api/` applies. Nginx opens a connection to `127.0.0.1:8000` and sends the request on, with extra headers it sets itself: `X-Forwarded-For: 127.0.0.1` (who really called), `X-Forwarded-Proto: http`, `X-Request-ID: <random>`.

**Step 12: the backend says no.** The backend (details in 4.3) finds no session cookie, so there is no user, so it answers `401 You are not logged in.`. Nginx passes the answer back and adds the security headers.

**Step 13: the login screen.** `App` receives the 401 and interprets it as "not logged in": it stores `user = null`, and renders `<LoginPage />`. **This is the moment the user sees the login form.** It was drawn by JavaScript in the browser; the server never sent a login page.

The browser console and Network tab show one red 401. That is normal: it is the question "am I logged in?" being answered "no".

### 4.3 The user types a username and password and clicks Log in

Now follow the data all the way down and back. Letters A to H follow the request down and back up.

**A. In the browser (React).** `AuthForm` collects the two fields. On submit, `login(username, password)` runs, which calls `request('POST', '/auth/login', {...})` in `client.ts`. That function calls the browser's `fetch`:

```text
POST /api/v1/auth/login
Content-Type: application/json
body: {"username":"asha","password":"mango-river-bicycle"}
```

The button is disabled while waiting, so a double click cannot send two requests. The browser adds, by itself and in a way the page's code cannot fake: `Host: todo.localhost:8080` and `Origin: http://todo.localhost:8080` (which page the request came from).

**B. Over the connection to Nginx.** Plain HTTP, on your own computer. (On a real network this is where HTTPS would encrypt it: the reason stage 2 exists.)

**C. In Nginx.**

1. The Host is right, so our site is chosen.
2. The path `/api/v1/auth/login` matches the special `location ~ ^/api/v1/auth/(login|register)$`. It has a **rate limit**: about 30 requests a minute per client address, with a burst of 20. Over that: Nginx answers `429` itself and the backend never hears of it.
3. The body is under 16 kB, so it is accepted (bigger: `413`).
4. Nginx forwards the request to `127.0.0.1:8000`, setting `X-Forwarded-For` to the real caller (it **replaces** anything the client sent) and `X-Request-ID`.
5. It writes nothing yet; the log line is written when the answer is done.

**D. In the backend: before the route.**

1. **uvicorn** reads the bytes. Because `proxy_headers=True` and the sender (127.0.0.1) is in `TRUSTED_PROXY_IPS`, it believes `X-Forwarded-For` and records the real client address.
2. **RequestContextMiddleware** takes Nginx's `X-Request-ID` (only if it is exactly 32 lowercase hex characters, otherwise it makes its own) and starts a timer.
3. **RequestGuardMiddleware** (because this method changes data) checks: is `Origin` in `ALLOWED_ORIGINS`? (`http://todo.localhost:8080` must be there, or the answer is 403.) Is the body at most 16 kB? Is it JSON? Any "no" stops here.

**E. In the backend: the route.**

1. **FastAPI** finds `POST /api/v1/auth/login`, and **Pydantic** checks the body has a valid `username` and `password` (422 if not).
2. The `rate_limit` dependency counts this attempt for this address and path: more than 10 in 60 seconds means `429` with a JSON message. (Nginx's limit is the outer wall; this is the inner one.)
3. The `Database` dependency opens **one database transaction** for this request.
4. The **service** `auth.login` runs:
   1. The **repository** asks the database: `SELECT ... FROM users WHERE username = 'asha'`.
   2. **Argon2** checks the password against the stored hash. This is deliberately slow (about 0.1 s), which makes password guessing expensive. If the user does not exist, it still checks against a dummy hash, so both failures take the same time and give the same message ("Wrong username or password").
   3. Old expired sessions of this user are removed.
   4. A random **session token** is made (`secrets.token_urlsafe(32)`). Its SHA-256 hash is stored in the `sessions` table with the user id and an expiry (7 days). **The token itself is never stored**: someone who steals the database cannot use the table to log in.

**F. In the database.** PostgreSQL receives the SQL from the backend, logged in as `todo_app`. It checks that `todo_app` may `SELECT` from `users` and `INSERT` into `sessions` (it may), checks the table constraints (hash length is 32 bytes, expiry is after creation) and writes the row. Everything is in one transaction.

**G. Back up the chain.**

1. The transaction **commits before the response is sent**. So "success" means the session is really on disk.
2. The route returns `204 No Content` and sets the cookie:

```http
HTTP/1.1 204 No Content
Set-Cookie: todo_session=sVeXkr0v...; HttpOnly; Max-Age=604800; Path=/api; SameSite=lax
X-Request-ID: 9bb1a5ed991caa93b3bffba03153ff78
Cache-Control: no-store
```

3. The middleware writes **one JSON log line** (request id, client, method, path, status, duration) and the response goes out.
4. **Nginx** receives it, adds its security headers, passes it to the browser and writes **its own JSON access line**, with the *same* `request_id`.
5. The **browser** stores the cookie. `HttpOnly` means JavaScript cannot read it (so injected script cannot steal it); `Path=/api` means it is sent only with `/api` requests, never with page or file requests; `SameSite=lax` means other sites cannot make your browser send it with their POST requests.

**H. In the browser again.** `login()` resolved, so `LoginPage` calls `onLogin`, which runs `checkLogin()` again: `GET /api/v1/auth/me`. This time the browser attaches `Cookie: todo_session=...`. The backend hashes the token, finds the session row, joins the user, and answers `200 {"id": "...", "username": "asha"}`. `App` stores the user and renders `<TodosPage />`; that calls `GET /api/v1/todos`, the list arrives as JSON, and React draws it.

**Total:** one click produced about six requests (page, script, CSS, first "am I logged in", login, second "am I logged in", list). Only the three API ones reached Python and the database; the first three were Nginx reading files.

### 4.4 What if something goes wrong along the way?

| Where | What goes wrong | What the user sees | Who answers |
|---|---|---|---|
| Browser | Wrong host name (`127.0.0.1:8080`) | Empty page / connection reset | Nginx, closing the connection (444) |
| Nginx | Too many logins | `429` plain page | Nginx |
| Nginx | Body over 16 kB | `413` | Nginx |
| Nginx → backend | Backend not running | `502 Bad Gateway` | Nginx |
| Backend guard | Origin not in `ALLOWED_ORIGINS` | `403` JSON | Backend |
| Backend | Wrong password | `401` "Wrong username or password" | Backend |
| Backend | Too many attempts | `429` JSON | Backend |
| Backend → database | Database down | `503` | Backend |
| Database | Rule broken (should not happen) | `500`, nothing saved | Backend, after rollback |

Because the **format** of an error differs (HTML from Nginx, JSON from the backend), you can tell which layer refused you.

## 5. What changed when we added Nginx

### 5.1 Vite versus Nginx: the difference

Vite's dev server is a tool for *writing* code; Nginx is a server for *running* it.

| | Vite dev server (`npm start`) | Nginx |
|---|---|---|
| Purpose | Development | Serving the finished site |
| What it serves | The files in `frontend/src`, **converted on request**, as many separate modules | The **built** bundle: a few optimised files |
| `index.html` it sends | Has `<script src="/src/main.tsx">`, i.e. your TypeScript source | Has `<script src="/assets/index-5UAE8RtY.js">`, i.e. the compiled bundle |
| Live updates | Yes: it pushes changes into the open page (hot reload), through an extra connection | No: you rebuild and publish |
| Speed for visitors | Slower, many requests | Fast: compressed, cached for a year |
| Forwarding `/api` | Vite's `proxy` setting in `vite.config.ts`, to `BACKEND_URL` | Nginx's `location /api/` and `proxy_pass` |
| Protections | None to speak of | Rate limit, size and time limits, host check, security headers, hidden files blocked |
| Security headers / CSP | None. (A strict CSP would even break its hot reload.) | Yes, on every answer |
| Logs | Terminal messages | JSON access log with request id, rotated daily |
| Runs as | Your user, while a terminal is open | A system service, from boot, under its own users |
| Address | `127.0.0.1:5173` | `todo.localhost:8080` |
| What the backend sees as `Origin` | `http://127.0.0.1:5173` | `http://todo.localhost:8080` |

The browser's behaviour is the same in both cases: it asks one address for the page and the same address for `/api`. Only *who answers on that address* changed.

### 5.2 What changed in the code

We changed very little, on purpose. **The React code did not change at all**, because it already used relative addresses (`/api/v1/...`). That is the main reason that design was chosen.

**Backend (so that it works behind a proxy; tests went from 62 to 63):**

| File | Change | Why |
|---|---|---|
| `backend/app/core/config.py` | New required setting `trusted_proxy_ips` | Which addresses may report "the real client is X" |
| `backend/main.py` | `proxy_headers=True, forwarded_allow_ips=settings.trusted_proxy_ips` (was `proxy_headers=False`) | Behind a proxy every request comes from `127.0.0.1`. Now the backend learns the real caller, but only believes the header from the proxy |
| `backend/app/core/middleware.py` | Uses Nginx's `X-Request-ID` if it is exactly 32 lowercase hex characters; logs `client` | One id in both logs; the strict shape stops log forging |
| `backend/app/core/logging.py` | `client` is a logged field | See above |
| `backend/.env.example` | `ALLOWED_ORIGINS` gets `http://todo.localhost:8080`; new `TRUSTED_PROXY_IPS=127.0.0.1` | The browser's `Origin` is now the Nginx address |
| `backend/tests/` | Setting added to the test fixture; one new test for the request-id rule | |

**Frontend:** only `playwright.config.ts` got an optional `E2E_BASE_URL`, so the browser test can also run against Nginx.

**New: `ops/nginx/`**, everything for Nginx: `todo-global.conf`, `todo-headers.conf`, `todo-proxy.conf`, `todo.conf`, and the scripts `install.sh`, `deploy-frontend.sh`, `smoke-test.sh`.

**Your own `backend/.env`** needs two edits, because it is not in Git: add `TRUSTED_PROXY_IPS=127.0.0.1` and add `http://todo.localhost:8080` to `ALLOWED_ORIGINS`. `ops/README.md` has the commands.

### 5.3 What Nginx now does that the backend used to do alone

| Job | Before | Now |
|---|---|---|
| Serve the page | Vite | Nginx |
| Forward `/api` | Vite proxy | Nginx |
| Limit login attempts | Backend only | Nginx first, then backend |
| Limit body size | Backend | Nginx, then backend |
| Know the caller's address | Direct connection | `X-Forwarded-For` from Nginx, trusted only from `TRUSTED_PROXY_IPS` |
| Security headers | None | Nginx, on every answer |
| Request id | Backend made it | Nginx makes it, backend reuses it |

Doing a job twice on purpose is **defence in depth**: if one layer is wrong or bypassed, another still protects.

## 6. The system from a DevOps point of view

### 6.1 The DevOps jobs, and where each one lives here

| Job | In this project |
|---|---|
| **Configuration** | `backend/.env`, `frontend/.env`, `/etc/todo-backup.conf`. Never in code. `.env.example` lists every name |
| **Secrets** | Database passwords in `backend/.env` only (`chmod 600`), never committed. The backup user has no password at all |
| **Provisioning** (setting up a machine) | `scripts/setup_db.sql`, `ops/nginx/install.sh`, `ops/backup/install.sh`: repeatable, safe to run again |
| **Database change management** | Alembic migrations, tested up and down |
| **Build** | `npm run build` (frontend), `pip install -r requirements.txt` (backend, exact versions pinned) |
| **Deploy** | Frontend: `deploy-frontend.sh` (release folder + atomic switch + rollback). Backend: restart `main.py` (manual for now) |
| **Process management** | Nginx, PostgreSQL and cron run under `systemd`. The backend does not: a gap to close later |
| **Observability** | JSON logs from Nginx and backend sharing a request id; health endpoints `/api/v1/health/live` and `/ready` |
| **Testing** | pytest (63, real database), Vitest (4), Playwright (end to end), `smoke-test.sh` (the whole stack) |
| **Security** | Least privilege, hashing, rate limits, CSP, trust boundaries (see 6.2) |
| **Backup and recovery** | Hourly cron, verified dumps, retention, restore test |
| **Log management** | logrotate for Nginx (Ubuntu's own file) and for backups (ours) |
| **Version control** | Git, with `.gitignore` keeping secrets and installed packages out |

### 6.2 Trust boundaries: who is believed, and why

```text
 Internet / anyone ----x---- not reachable at all (everything on 127.0.0.1)

 Browser  ---(untrusted)--->  Nginx  ---(trusted: it sets the headers)--->  Backend
                                                                              |
                                                       (limited database user)|
                                                                              v
                                                                          PostgreSQL
```

- **The browser is never trusted.** Anything it sends is validated again.
- **Nginx is trusted by the backend, but only for what it says about the caller** (`X-Forwarded-For`), and only when the connection really comes from `TRUSTED_PROXY_IPS`.
- **The backend is trusted by the database only as `todo_app`**: read and write rows, nothing else.
- **The backup job is trusted only to read.**
- **That is why the backend must listen on `127.0.0.1` only.** If port 8000 were open to a network, anyone could talk to it directly and claim any address.

### 6.3 What is automatic, and what you still do by hand

| Automatic | By hand |
|---|---|
| Nginx and PostgreSQL start at boot | Starting the backend (`python3 main.py`) |
| Hourly backup check, retention, log rotation | Running migrations after a change (`alembic upgrade head`) |
| Nginx log rotation | Publishing a new frontend (`deploy-frontend.sh`) |
| | Running the tests |
| | Reading logs |
| | Committing to Git |

### 6.4 Where to look when something breaks

Work from the bottom up, one layer at a time:

```bash
sudo systemctl status postgresql          # 1. database up?
curl -s http://127.0.0.1:8000/api/v1/health/ready      # 2. backend up, and can it reach the database?
curl -si --resolve todo.localhost:8080:127.0.0.1 http://todo.localhost:8080/api/v1/health/live   # 3. same, through Nginx
ops/nginx/smoke-test.sh                   # 4. all checks at once
sudo tail -n 5 /var/log/nginx/todo.error.log           # 5. what did Nginx say?
```

Then compare: a backend that answers directly but not through Nginx points at Nginx; one that fails directly points at the backend or the database. The request id in the Nginx log and the backend log lets you follow a single request through both.

### 6.5 What is missing yet, and what each missing piece teaches

| Not done | Why it matters | Teaches |
|---|---|---|
| **HTTPS** (stage 2) | Passwords and cookies cross the network readable. **Do not expose this to a network before it** | Certificates, TLS, secure cookies, HSTS |
| Backend as a service | It stops when the terminal closes or the laptop restarts | `systemd` units |
| Containers | Setup is many manual steps, different on each machine | Docker, Compose |
| CI/CD | Tests, build and deploy are run by hand | Pipelines |
| Off-machine, encrypted backups | Backups share the disk with the database | Backup strategy (3-2-1) |
| Monitoring and alerts | You find problems by reading logs | Metrics, alerting |
| Shared rate-limit state | In-memory limit counts per backend process | Redis, shared state |

These are the natural next steps, one at a time. Each one replaces a manual step in this project with an automatic one.

## 7. Key terms

| Term | Meaning |
|---|---|
| API | The fixed list of requests a program answers |
| Asset | A file the page needs: JavaScript, CSS, images |
| Atomic | Happens completely or not at all |
| Authentication / authorization | Proving who you are / deciding what you may do |
| Build | Turning source code into the files that run |
| Cookie | A small value the browser stores and sends back; ours holds the session token |
| Constraint | A rule the database enforces itself |
| CSP | A header telling the browser what a page may load and run |
| Defence in depth | Several independent protections for the same thing |
| Hash | A one-way fingerprint; used for passwords (Argon2) and session tokens (SHA-256) |
| Least privilege | Giving each program only the rights it needs |
| Localhost / 127.0.0.1 | This computer |
| Middleware | Code that runs around every request |
| Migration | A versioned change to the database structure |
| Origin | Scheme + host + port of a page (`http://todo.localhost:8080`) |
| Port | A numbered door on a computer; a program listens at one |
| Rate limit | A cap on how often one caller may do something |
| Release | One published build of the frontend, in its own folder |
| Reverse proxy | A server that receives requests on behalf of other servers and passes them on |
| Rollback | Going back to the previous working version |
| Session | The server's record that a login happened |
| SPA | Single-page application: one HTML file, with the app running in the browser |
| Static / dynamic | Served as a ready file / computed by a program for each request |
| Transaction | An all-or-nothing group of database changes |
| Upstream | Nginx's word for the backend it forwards to |
| X-Forwarded-For | A header carrying the original caller's address through a proxy |