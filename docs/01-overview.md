# Guide 1: The whole picture

This is written for a beginner. Read it from top to bottom before the others.

| Guide | What it teaches |
|---|---|
| **1. This file** | Basic ideas, how the parts connect, setup, Git, troubleshooting, glossary |
| 2. `02-backend-and-database.md` | Databases, SQL, the Python backend, login and security in depth, tests |
| 3. `03-frontend.md` | How a web page works, React, TypeScript, the browser tools |
| 4. `04-backups.md` | Linux users and permissions, shell scripting, the backup job, building your own |
| 5. `05-nginx.md` | The web server in front of the app: reverse proxy, caching, rate limits, headers, releases |

## Contents

1. [What you built](#1-what-you-built)
2. [Computer basics](#2-computer-basics)
3. [How the web talks: HTTP](#3-how-the-web-talks-http)
4. [The three parts of the app](#4-the-three-parts-of-the-app)
5. [Every tool, and why it is here](#5-every-tool-and-why-it-is-here)
6. [Every folder and file](#6-every-folder-and-file)
7. [Settings and secrets](#7-settings-and-secrets)
8. [Dependencies and virtual environments](#8-dependencies-and-virtual-environments)
9. [Setting up, command by command](#9-setting-up-command-by-command)
10. [Running it every day](#10-running-it-every-day)
11. [One todo, from click to disk](#11-one-todo-from-click-to-disk)
12. [Git from zero](#12-git-from-zero)
13. [Security ideas used everywhere](#13-security-ideas-used-everywhere)
14. [Testing and logs](#14-testing-and-logs)
15. [Troubleshooting](#15-troubleshooting)
16. [What this project does not do yet](#16-what-this-project-does-not-do-yet)
17. [Glossary](#17-glossary)

## 1. What you built

A website where a person registers, logs in and keeps a list of todos. Each todo has a date, a time and a description, and can be marked done or deleted. Each person sees only their own.

The app is small on purpose. The interesting part is everything around it: where data is kept, who may touch it, what happens when something fails, and how to get the data back. Those questions are what DevOps is about.

**DevOps** means caring about the whole life of software, not only writing it: setting it up, running it, watching it, securing it, backing it up and updating it, preferably with scripts instead of by hand.

## 2. Computer basics

### Program and process

A **program** is a file with instructions. A **process** is a program that is running right now. The same program can run as several processes. Each process has a number, the **PID**. When you run `python main.py`, a process starts; **Ctrl+C** asks it to stop.

A **service** (or daemon) is a process that runs in the background and starts with the computer. PostgreSQL and cron are services. Your backend and frontend are not (yet): they stop when you close their terminals.

```bash
ps aux | grep main.py          # find the backend process
systemctl status postgresql    # look at a service
systemctl status cron
```

### Terminal and shell

The **terminal** is the window. The **shell** (on Ubuntu, `bash`) is the program inside it that reads your commands. The **prompt** tells you where you are:

```text
(backend) albertsebastiank@TI-LAP-790:~/Desktop/todo/backend$
    |            |             |                 |
 virtual     your user      computer        current folder (~ is your home)
environment
```

| Command | Meaning |
|---|---|
| `pwd` | Print the current folder |
| `ls -la` | List everything, including hidden files (names starting with `.`) |
| `cd folder`, `cd ..` | Go into a folder; go up one |
| `cat file` | Show a file |
| `nano file` | Edit a file (Ctrl+O saves, Ctrl+X exits) |
| `sudo command` | Run as the administrator (`root`) |
| `command --help`, `man command` | Read about a command |

### IP address, port and localhost

Computers find each other by **IP address**. Many programs on one computer can use the network, so each listens on a numbered **port**. Think of the IP address as a building and the port as a flat number.

`127.0.0.1`, also called **localhost**, always means "this computer". A program listening there cannot be reached from any other computer. That is one of your main protections today.

| Port | Who listens |
|---|---|
| 5173 | The frontend (Vite) |
| 8000 | The backend (FastAPI) |
| 5432 | PostgreSQL |
| 5174, 8001 | Temporary copies used by the browser test |

```bash
ss -ltnp     # which ports are being listened on (add sudo to see all program names)
```

### Client and server

A **server** waits for requests. A **client** sends them. The words describe roles, not machines: your browser is a client of the frontend, and the backend is a *server* to the browser but a *client* of PostgreSQL. All of them can live on one laptop.

## 3. How the web talks: HTTP

**HTTP** is the language browsers and servers speak. The client sends a **request**; the server returns one **response**.

### A URL, taken apart

```text
http://127.0.0.1:8000/api/v1/todos?limit=50
 |         |       |        |          |
scheme    host    port    path    query string
```

`/api/v1` means "this is the API, version 1". If the API ever changes in a way that would break old clients, a `/api/v2` can be added beside it.

### A real request and response

This is logging in, as captured from this app:

```http
POST /api/v1/auth/login HTTP/1.1          <- method, path, protocol version
Host: 127.0.0.1:8000                      <- headers: facts about the request
Origin: http://127.0.0.1:8000
Content-Type: application/json
                                          <- empty line
{"username":"asha","password":"mango-river-bicycle"}     <- body
```

```http
HTTP/1.1 204 No Content                   <- status code
set-cookie: todo_session=sVeXkr0v...; HttpOnly; Max-Age=604800; Path=/api; SameSite=lax
x-request-id: d9420dda74bd41abb88ce00a28f0983b
cache-control: no-store
```

### Methods

| Method | Meaning | Used here for |
|---|---|---|
| `GET` | Read; changes nothing | list todos, who am I |
| `POST` | Create, or perform an action | register, login, logout, add todo |
| `PATCH` | Change part of something | mark done |
| `DELETE` | Remove | delete todo |

### Status codes

The first digit gives the family: **2** success, **4** the client's mistake, **5** the server's problem.

| Code | Name | When this app sends it |
|---|---|---|
| 200 | OK | Data returned |
| 201 | Created | A user or todo was made |
| 204 | No Content | Success with nothing to say |
| 401 | Unauthorized | Not logged in, or wrong password |
| 403 | Forbidden | The request came from a page that is not allowed |
| 404 | Not Found | No such todo (or it is someone else's) |
| 409 | Conflict | Username taken, or a todo id already used |
| 413 | Too Large | Request body too big |
| 415 | Unsupported Media Type | Body is not JSON |
| 422 | Unprocessable | Data failed validation |
| 429 | Too Many Requests | Too many login or register attempts |
| 500 | Internal Server Error | A bug |
| 503 | Service Unavailable | The database is not reachable |

### JSON

**JSON** is a text format for data. Objects use `{ }`, lists use `[ ]`, text is in double quotes, and there are numbers, `true`, `false` and `null`.

```json
{"items": [{"description": "buy milk", "is_done": false}], "next_cursor": null}
```

### HTTP and HTTPS

Plain HTTP sends everything readably, **including passwords**. HTTPS encrypts it. This app uses plain HTTP, which is acceptable only because the traffic never leaves your laptop. Before anyone else connects to it, it needs HTTPS or an encrypted private network.

### Stateless

HTTP has no memory: each request stands alone. So how does the server know you logged in a minute ago? With a **cookie**, explained fully in Guide 2.

### API

An **API** (application programming interface) is the agreed set of requests a program answers. Because the backend is an API, the React page, the `/docs` page, `curl` and the tests can all use it.

```bash
curl -i http://127.0.0.1:8000/api/v1/health/live    # -i also shows status and headers
```

## 4. The three parts of the app

```text
 +----------------------- your laptop ------------------------+
 |                                                            |
 |  Browser  --HTTP-->  Vite :5173  --HTTP /api-->  FastAPI   |
 |  (shows the page)    (sends the page,             :8000    |
 |                       forwards /api)               |       |
 |                                             SQL as |       |
 |                                          todo_app  v       |
 |                      cron --> todo-backup -->  PostgreSQL  |
 |                                 (read only)       :5432    |
 |                                     |                      |
 |                                     v                      |
 |                             /var/backups/todo              |
 +------------------------------------------------------------+
```

| Part | Also called | Its job |
|---|---|---|
| Frontend | presentation tier | What the user sees. **Never trusted** |
| Backend | application tier | Checks and rules. The only door to the data |
| Database | data tier | Keeps the data safely and enforces basic rules |

**Why not let the browser talk to the database?** Anyone can read and change what runs in their own browser. A database password placed there would be public. So the browser may only ask, and the backend decides.

**Rules are checked more than once**, on purpose:

1. The form in the browser: quick, friendly feedback. Easy to bypass.
2. The backend: the real gatekeeper.
3. The database: a last safety net if the backend has a bug.

This is called **defence in depth**.

## 5. Every tool, and why it is here

| Tool | What it is | Why we use it |
|---|---|---|
| **Python** 3.14 | Programming language | Backend |
| **uv** | Installs Python versions and makes virtual environments | Leaves Ubuntu's own Python alone |
| **pip** | Installs Python packages | Reads `requirements.txt` |
| **FastAPI** | Web framework | Turns functions into API routes, validates input, builds `/docs` |
| **Uvicorn** | Web server for Python | Listens on the port and passes requests to FastAPI |
| **Pydantic** | Data validation | Describes what a valid request looks like |
| **SQLAlchemy** | ORM | Lets Python classes stand for tables |
| **psycopg** | Database driver | Carries SQL between Python and PostgreSQL |
| **Alembic** | Migration tool | Versions the database structure |
| **argon2-cffi** | Argon2 library | Hashes passwords |
| **PostgreSQL** 18 | Database server | Stores everything |
| **Node.js** 26 | Runs JavaScript outside a browser | Needed by the frontend tools |
| **nvm** | Installs Node versions | Per project versions |
| **npm** | Node's package manager | Reads `package.json` |
| **React** 19 | Library for building screens | Frontend |
| **TypeScript** | JavaScript with types | Catches mistakes before running |
| **Vite** | Dev server and builder | Serves the page and forwards `/api` |
| **pytest**, **Vitest**, **Playwright** | Test tools | Backend, screen and browser tests |
| **cron** | Scheduler | Runs the backup |
| **logrotate** | Log manager | Stops logs growing for ever |
| **Git** | Version control | History of your code |

A **library** is code you call. A **framework** is code that calls *you*: you write functions and FastAPI decides when to run them.

## 6. Every folder and file

```text
todo/
├── README.md              setup commands
├── .gitignore             what Git must never store
├── docs/                  the spec and these guides
├── backend/
│   ├── main.py            starts the server
│   ├── .env               your secrets (never committed)
│   ├── .env.example       the same names with fake values
│   ├── requirements.in    packages we chose
│   ├── requirements.txt   exact versions of everything
│   ├── requirements-dev.* extra packages for testing
│   ├── alembic.ini        migration tool settings
│   ├── pytest.ini         test settings
│   ├── .venv/             installed Python packages (not committed)
│   ├── scripts/setup_db.sql     one-time database setup
│   ├── migrations/        env.py, script.py.mako, versions/
│   ├── tests/             automated tests
│   └── app/
│       ├── application.py builds the app
│       ├── api/           routes: auth, todos, health, deps
│       ├── services/      rules: auth, todos
│       ├── repositories/  database queries: users, sessions, todos
│       ├── models/        tables as classes: user, session, todo
│       ├── schemas/       request and response shapes
│       ├── core/          config, security, middleware, errors, logging, rate_limit
│       └── db/            base, session (connections)
├── frontend/
│   ├── index.html         the one page
│   ├── package.json       packages and commands
│   ├── package-lock.json  exact versions of everything
│   ├── .nvmrc             Node version
│   ├── vite.config.ts     dev server and proxy
│   ├── vitest.config.ts   screen test settings
│   ├── playwright.config.ts  browser test settings
│   ├── tsconfig.json      TypeScript settings
│   ├── .env               host, port, backend address
│   ├── src/               the React code
│   ├── tests/, e2e/       tests
│   └── node_modules/      installed packages (not committed)
├── ops/backup/            backup, restore, cron, log rotation
└── ops/nginx/             Nginx configuration, install, publish and test scripts
```

Files named `__init__.py` are usually empty. They mark a folder as a Python **package**, so that `from app.core.config import Settings` works. `__pycache__` folders hold Python's compiled cache and can be ignored.

The split into folders is called **separation of concerns**: each file has one kind of job, so you know where to look and can change one without breaking the rest.

## 7. Settings and secrets

**Configuration** is anything that differs between computers: addresses, ports, passwords. It does not belong in code, because the same code should run on your laptop, a friend's machine or a server.

An **environment variable** is a named value given to a process.

```bash
export GREETING=hello
echo $GREETING          # hello
```

A **.env file** lists such values, one `NAME=value` per line. The backend reads `backend/.env`; Vite reads `frontend/.env`. A real environment variable overrides the file.

| File | Committed to Git? | Contains |
|---|---|---|
| `.env` | **No** | Real values, including passwords |
| `.env.example` | Yes | Every name, with `CHANGE_ME` |

A **secret** is anything that grants access: passwords, keys, tokens. Once a secret is committed it stays in Git history even if you delete the line later; the only real fix is to change the secret. You nearly committed `.env` early on, and checking `git status` caught it.

`chmod 600 .env` means only you can read and write the file.

## 8. Dependencies and virtual environments

A **dependency** is someone else's package your code needs. Those packages have their own dependencies (**indirect** ones).

A **virtual environment** (`.venv`) is a private folder of Python packages for one project. Ubuntu relies on its own Python packages; installing into them could break the system. Activating the environment makes `python` and `pip` refer to the private copy:

```bash
source .venv/bin/activate     # prompt shows (backend)
which python                  # .../backend/.venv/bin/python
deactivate                    # leave it
```

**Pinning** means recording exact versions, so that today's working install can be repeated next year.

| | Backend | Frontend |
|---|---|---|
| What you asked for | `requirements.in` | `package.json` |
| Exact versions of everything | `requirements.txt` | `package-lock.json` |
| Install | `pip install -r requirements.txt` | `npm ci` |
| Installed into | `.venv/` | `node_modules/` |

Both installed folders can be deleted and rebuilt, so they are not committed. The two "exact version" files **are** committed.

A **development** dependency (such as pytest) is needed to work on the code, not to run it.

## 9. Setting up, command by command

You have done this. Here is what each command meant.

| Command | What it did |
|---|---|
| `sudo apt update` | Refreshed Ubuntu's list of available packages |
| `sudo apt install -y git curl unzip openssl postgresql-common` | Installed tools; `-y` answers yes |
| `sudo .../apt.postgresql.org.sh` | Added PostgreSQL's own package source, which has version 18 |
| `sudo apt install -y postgresql-18` | Installed and started the database server |
| `pg_lsclusters` | Showed running database clusters and their ports |
| `curl -LsSf https://astral.sh/uv/install.sh \| sh` | Downloaded uv's install script and ran it |
| `openssl rand -hex 24` | Made a random 48 character password |
| `sudo -u postgres psql -f - < scripts/setup_db.sql` | Ran the setup SQL as the database superuser |
| `sudo -u postgres psql -c '\password todo_app'` | Set a password without writing it anywhere |
| `uv venv --seed --python 3.14` | Made `.venv` with Python 3.14 and pip |
| `cp .env.example .env` then edit | Made your settings file |
| `alembic upgrade head` | Created the tables |
| `nvm install`, `npm ci` | Installed Node and the frontend packages |

`curl ... | sh` runs whatever the website sends. Do that only with sources you trust, and read the script first when unsure.

A **database cluster** in PostgreSQL means one running server with its data folder, holding several databases (`todo`, `todo_test`). It does not mean several computers.

## 10. Running it every day

PostgreSQL and cron already run by themselves.

```bash
# Terminal 1
cd ~/Desktop/todo/backend
source .venv/bin/activate
alembic upgrade head          # harmless if nothing is new
python main.py

# Terminal 2
cd ~/Desktop/todo/frontend
npm start
```

Open `http://127.0.0.1:5173`. Stop each with **Ctrl+C**.

Order matters: the database must be up before the backend can answer, and the backend before the page can do anything. `GET /api/v1/health/ready` tells you whether the first two are fine.

## 11. One todo, from click to disk

You type a date, time and "buy milk", and press **Add**.

1. **Browser form.** HTML checks that all fields are filled. React's `TodoForm` runs.
2. It creates a random **id**, and combines your date and time (India time) into one exact moment.
3. `client.ts` calls `fetch`, building a `POST /api/v1/todos` request with a JSON body. The browser attaches your session cookie and the `Origin` header by itself.
4. **Vite** receives it on port 5173 and forwards it to port 8000.
5. **Uvicorn** reads the bytes and hands the request to the app.
6. **Middleware** gives it a request id and checks origin, size and type.
7. **FastAPI** finds the route for `POST /todos`, and **Pydantic** validates the body.
8. **Authentication**: the cookie is turned into a user. No user means `401`.
9. The **service** applies the rules; the **repository** builds the SQL.
10. **PostgreSQL** checks permissions and constraints, and writes the row.
11. The transaction **commits**: the row is now safely on disk.
12. The response `201` travels back. React adds the row to the list.
13. The backend writes one **log line**.

If any step from 6 to 11 fails, nothing is saved, you see a message, and your text stays in the form.

## 12. Git from zero

**Git** records snapshots of your project.

| Word | Meaning |
|---|---|
| Repository | A project folder that Git tracks; its history is in `.git/` |
| Working tree | The files as they are now |
| Staging area | What will go into the next snapshot |
| Commit | A saved snapshot with a message and an id such as `f819631` |
| Branch | A named line of commits; yours is `main` |

```text
 edit files  --git add-->  staging area  --git commit-->  history
```

| Command | Meaning |
|---|---|
| `git init -b main` | Start a repository |
| `git status` | What changed, and what is staged |
| `git diff` | Show unstaged changes line by line |
| `git diff --staged` | Show what will be committed |
| `git add .` | Stage everything not ignored |
| `git commit -m "message"` | Save the snapshot |
| `git log --oneline` | List commits |
| `git restore --staged FILE` | Unstage |
| `git restore FILE` | Throw away changes to a file (they are gone) |

`.gitignore` lists what Git must not track: `.env`, `.venv/`, `node_modules/`, caches. It applies from the folder it is in downwards, inside its repository. That is why creating the repository inside `backend/` once made Git ignore your ignore rules.

Your repository exists only on your laptop. Pushing it to a private repository on GitHub would protect the **code** against a disk failure.

## 13. Security ideas used everywhere

| Idea | Meaning | Example here |
|---|---|---|
| Least privilege | Give only the rights needed | `todo_app` cannot drop a table; backup can only read |
| Defence in depth | Several independent protections | Browser, backend and database checks |
| Never trust input | Check everything from outside | Pydantic and constraints |
| Fail closed | When unsure, refuse | Missing setting stops the app; unknown origin is refused |
| Reveal little | Errors must not help an attacker | Same message for wrong user or password |
| Secrets outside code | Nothing sensitive in Git | `.env` |
| Plan for leaks | Make stolen data less useful | Hashed passwords and session tokens |
| Be able to recover | Assume something will be lost | Backups and restore tests |

No system is perfectly safe. The aim is to make mistakes unlikely, limit the damage and be able to recover.

## 14. Testing and logs

An **automated test** is code that checks other code. Run tests after every change.

| Kind | Checks | Here |
|---|---|---|
| Unit / component | One small part | `npm test` |
| Integration | Parts working together | `pytest` (API with a real database) |
| End to end | The whole app as a user | `npm run test:e2e` |

A **log** is a program's diary. The backend writes one JSON object per line, easy for both people and tools to read:

```json
{"time": "2026-12-15T04:40:29.083013+00:00", "level": "INFO", "logger": "app.request", "message": "request", "request_id": "bbf31a99d24242c1959c1af3cb150532", "method": "POST", "path": "/api/v1/auth/register", "status": 201, "duration_ms": 117.5}
```

Levels from least to most serious: `DEBUG`, `INFO`, `WARNING`, `ERROR`. Times end in `+00:00`: they are in **UTC**, which is 5 hours 30 minutes behind India. Logs never contain passwords, cookies or descriptions.

## 15. Troubleshooting

Work from the bottom layer up: database, then backend, then frontend. Read the **first** error message, not only the last line.

| Symptom | Likely cause and fix |
|---|---|
| `command not found: alembic` | Virtual environment not active: `source .venv/bin/activate` |
| `command not found: npm` | Open a new terminal so `nvm` loads |
| `Address already in use` | An old server still runs: `ss -ltnp \| grep 8000` |
| `password authentication failed` | Wrong password in `.env` |
| `connection refused` on 5432 | PostgreSQL is down: `sudo systemctl start postgresql` |
| Settings error at startup | A name is missing from `.env`; compare with `.env.example` |
| Page says it cannot reach the server | Backend is not running |
| `403` on saving | You opened an address that is not in `ALLOWED_ORIGINS` |
| `429` | Wait a minute |
| `health/ready` says schema not up to date | `alembic upgrade head` |
| Logged out when switching between `localhost` and `127.0.0.1` | They are different hosts to a browser, with separate cookies |

## 16. What this project does not do yet

- No HTTPS; it listens on your laptop only.
- No password reset, password change or account deletion.
- No automatic start of the backend and frontend at boot.
- No production web server; Vite's dev server is for development.
- Rate limiting is in one process's memory.
- Backups are on the same disk and are not encrypted.
- No monitoring or alerts: you must read logs yourself.
- No CI pipeline, containers or remote deployment.

These are good topics to learn next, one at a time.

## 17. Glossary

| Term | Meaning |
|---|---|
| API | The requests a program answers |
| Authentication | Proving who you are |
| Authorization | Deciding what you may do |
| Backup | A separate copy kept for recovery |
| Client / server | Asker / answerer |
| Commit (database) | Make a transaction permanent |
| Commit (Git) | Save a snapshot |
| Constraint | A rule the database enforces |
| Cookie | A small value a browser stores and sends back |
| CORS | Browser rules for calling a different origin |
| CSRF | Another site making your browser act as you |
| Daemon / service | A background process |
| Dependency | A package your code needs |
| Endpoint / route | One method and path of an API |
| Hash | A one-way fingerprint of data |
| Idempotent | Safe to repeat |
| Index | A lookup structure that speeds searches |
| Localhost | This computer |
| Middleware | Code around every request |
| Migration | A versioned change to the database structure |
| ORM | Maps classes to tables |
| Origin | Scheme, host and port of a page |
| Port | Number identifying a listening program |
| Proxy | Forwards requests on behalf of another |
| Root | The administrator user on Linux |
| Salt | Random data mixed into a password hash |
| Session | The server's record that you are logged in |
| SQL | The language of relational databases |
| Token | A secret string that stands for a login |
| Transaction | All-or-nothing group of changes |
| UTC | The world's reference time |
| UUID | A 128 bit id, practically never repeated |
| XSS | Injecting script into a page |
