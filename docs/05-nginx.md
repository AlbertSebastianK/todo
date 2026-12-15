# 5. Nginx: the front door of the app

This guide explains the Nginx part of the project, **stage 1 (plain HTTP)**. It assumes you have never used Nginx. Read it top to bottom once; later use the table of contents to jump around.

Where this fits: guide 1 gives the overview, guide 2 explains the backend and the database, guide 3 the React frontend, guide 4 the backups. This guide adds one more piece, a web server in front of everything. Stage 2 (HTTPS, certificates) comes after this and is **not** covered here.

**Contents**

1. What Nginx is, and why we use it
2. The picture: who talks to whom
3. What changed in the project
4. Install it (step by step)
5. Every file, line by line
6. Publishing the frontend (releases, rollback)
7. Rate limiting: two layers
8. The real client address and why `X-Forwarded-For` is dangerous
9. Logs: reading them, following one request
10. Security headers and the CSP
11. Try it yourself (practice)
12. Troubleshooting
13. Cheat sheet
14. What comes in stage 2

---

## 1. What Nginx is, and why we use it

Nginx (say "engine-x") is a **web server**. It is a program that listens on a network port, receives HTTP requests and either

- sends back a **file** from disk (our built React app: `index.html`, a `.js` file, a `.css` file), or
- **passes the request on** to another program and sends that program's answer back. This is called a **reverse proxy**. Our "other program" is the FastAPI backend.

Until now you ran two programs by hand: the Vite dev server (port 5173) for the page and uvicorn (port 8000) for the API. That is fine for development, but a real site is not run that way:

| Problem with the development setup | What Nginx does about it |
|---|---|
| The Vite dev server is a developer tool: slow, not hardened, not meant for visitors. | Nginx serves the **built** files (`npm run build`), which are plain static files. Nginx is excellent at that. |
| Page and API live on two ports, so we needed a proxy trick and CORS settings. | Browsers talk to **one address**. Nginx sends `/api/...` to Python and everything else to the files. |
| Python sees every request directly, including junk and floods. | Nginx rejects oversized bodies, slow connections, unknown host names and login floods **before** Python spends any time on them. |
| Security headers had to be added in many places. | One shared file adds them to every answer. |
| Logs only existed in Python. | Nginx writes its own access log, with a request id we can find in the backend log too. |

Think of Nginx as the **reception desk of a building**: visitors only ever talk to reception; reception decides where they go and turns away the ones who should not come in. The backend sits in a back office that nobody can reach directly (it only listens on `127.0.0.1`, "this computer only").

## 2. The picture: who talks to whom

```
Browser
   │  http://todo.localhost:8080/...
   ▼
┌─────────────── Nginx (127.0.0.1:8080) ────────────────┐
│ wrong Host name?          → no answer (closes at once)│
│ /api/v1/auth/login|register → rate limit → backend    │
│ /api/...                   → backend                  │
│ /assets/...                → file (cached for a year) │
│ anything else              → index.html (React)       │
└───────────────┬───────────────────────────────────────┘
                │ only for /api   (X-Forwarded-For, X-Request-ID added)
                ▼
        FastAPI / uvicorn (127.0.0.1:8000)
                │
                ▼
          PostgreSQL (127.0.0.1:5432)
```

Three words you will see often:

- **Port**: a numbered door on a computer. 8080 is Nginx's, 8000 is the backend's, 5432 PostgreSQL's.
- **`127.0.0.1`** ("localhost"): the computer talking to itself. A program listening only there cannot be reached from the network.
- **`todo.localhost`**: a name that your browser automatically maps to `127.0.0.1` (every name ending in `.localhost` does; you need no `/etc/hosts` edit). We use a name instead of an IP because Nginx can then tell *which site* a request is for (the `Host` header), and because it behaves like a real domain name will later.

## 3. What changed in the project

Backend (small, tested; the test count went from 62 to **63**):

| File | Change | Why |
|---|---|---|
| `backend/app/core/config.py` | new required setting `trusted_proxy_ips` | Which addresses may tell the backend "the real client is X". |
| `backend/main.py` | uvicorn now runs with `proxy_headers=True, forwarded_allow_ips=...` | The backend learns the real client address from Nginx, and only believes it when it comes from a trusted address. Before, `proxy_headers=False` made everything look like it came from one address. |
| `backend/app/core/middleware.py` | takes the `X-Request-ID` sent by Nginx if it is exactly 32 lowercase hex characters; otherwise makes its own. The log line now has `client`. | One id in both logs. The format check stops anyone injecting weird text into our logs. |
| `backend/app/core/logging.py` | `client` is a logged field | See above. |
| `backend/.env.example` | `ALLOWED_ORIGINS` gains `http://todo.localhost:8080`; new `TRUSTED_PROXY_IPS=127.0.0.1` | The browser now sends `Origin: http://todo.localhost:8080`; the backend's origin check must allow it. |
| `backend/tests/*` | one new test for the request-id rule | |

New folder `ops/nginx/` with everything for Nginx: five config files and three scripts (section 5).

Frontend: no code change. `frontend/playwright.config.ts` got an optional `E2E_BASE_URL` (section 11).

## 4. Install it (step by step)

**Step 0: update your existing `backend/.env`.** Your file was made before this stage, so two lines are missing or old. From the `backend` folder:

```bash
cd ~/Desktop/todo/backend
echo 'TRUSTED_PROXY_IPS=127.0.0.1' >> .env
sed -i 's|^ALLOWED_ORIGINS=.*|&,http://todo.localhost:8080|' .env
grep -E '^(ALLOWED_ORIGINS|TRUSTED_PROXY_IPS)=' .env
```

The `sed` command means: on the line starting with `ALLOWED_ORIGINS=`, replace the whole line (`&` stands for what matched) with itself plus the new origin. The last command prints the two lines so you can check them. (They contain no secrets, so showing them is fine.)

Without `TRUSTED_PROXY_IPS` the backend refuses to start; that is on purpose, as with all our settings.

**Step 1: run the tests** (expect `63 passed`):

```bash
source .venv/bin/activate
pytest
```

**Step 2: install Nginx and our configuration** (needs `sudo`, because it writes into `/etc`):

```bash
cd ~/Desktop/todo
sudo bash ops/nginx/install.sh
```

What the script does, in order: installs the `nginx` package if missing; copies our files into `/etc/nginx`; links our site into `sites-enabled`; **removes Nginx's sample "Welcome to nginx" site** (it announces this); creates `/var/www/todo` (where the built page will live); runs `nginx -t` (a syntax check, so a typo cannot break the running server); enables Nginx at boot and reloads it. Running it again is safe.

**Step 3: build and publish the frontend** (as your normal user, *not* with sudo; the script asks for sudo itself and refuses to run as root):

```bash
cd ~/Desktop/todo/ops/nginx
./deploy-frontend.sh
```

**Step 4: start the backend** as always (`cd backend && source .venv/bin/activate && python3 main.py`).

You do **not** start the Vite dev server any more. Nginx is already running as a service.

**Step 5: check everything**:

```bash
cd ~/Desktop/todo/ops/nginx
./smoke-test.sh
```

You should see a list of lines starting with `ok`, and no `FAIL`. Then open **http://todo.localhost:8080** in your browser.

Note: `http://127.0.0.1:8080` shows *nothing* (the connection is closed). That is intended: the address is not our site's name, so the catch-all server drops it (section 5, `todo.conf`).

## 5. Every file, line by line

### 5.1 `todo-global.conf` → `/etc/nginx/conf.d/todo-global.conf`

Ubuntu's main `nginx.conf` includes every file in `conf.d/` inside its `http { }` block, so settings here apply to the whole server.

```nginx
server_tokens off;
```
Without this, Nginx writes its exact version into error pages and the `Server:` header. Attackers look up known bugs per version, so we say less.

```nginx
log_format todo_json escape=json '{"time":"$time_iso8601",...}';
```
Defines a **log format** named `todo_json`: one JSON object per line, like the backend log. `$variables` are filled in per request (`$remote_addr` the caller, `$request_id` a random id Nginx makes, `$status` the answer code, `$request_time` seconds spent). `escape=json` makes Nginx escape quotes and control characters in values, so a visitor cannot break the JSON by sending a cunning URL. We log `$uri` (without the query string) as `path`, because query strings can contain things we would not want in a log.

```nginx
client_header_timeout 10s;  client_body_timeout 10s;  send_timeout 10s;  keepalive_timeout 15s;
```
A connection that does not finish sending its request in 10 seconds is dropped. This blunts "slowloris" attacks, where an attacker opens thousands of connections and sends one byte a minute to use up the server. Idle keep-alive connections are closed after 15 s.

```nginx
limit_req_zone $binary_remote_addr zone=todo_auth:10m rate=30r/m;
limit_req_status 429;
limit_req_log_level warn;
```
Declares a **rate limit** called `todo_auth`: each client address may make **30 requests per minute** (one every 2 seconds on average). `$binary_remote_addr` is the address in a compact form (it saves memory); `10m` is the size of the memory area that remembers addresses (about 160,000 of them). Rejected requests get status **429 Too Many Requests**, and each rejection is written to the error log at level `warn`. The zone is only *declared* here; a `location` has to *use* it (5.4).

### 5.2 `todo-headers.conf` → `/etc/nginx/snippets/todo-headers.conf`

Seven `add_header ... always;` lines (details in section 10). `always` means "also on error answers such as 404 and 429"; without it Nginx only adds headers to successful answers.

### 5.3 `todo-proxy.conf` → `/etc/nginx/snippets/todo-proxy.conf`

Everything needed to hand a request to the backend:

| Line | Meaning |
|---|---|
| `proxy_pass http://127.0.0.1:8000;` | Send the request to the backend and return its answer. |
| `proxy_http_version 1.1;` + `proxy_set_header Connection "";` | Use HTTP/1.1 towards the backend so connections can be kept open and reused, which is faster. |
| `proxy_set_header Host $host;` | Tell the backend which name the browser used. |
| `proxy_set_header X-Forwarded-For $remote_addr;` | Tell the backend the real client address (section 8). It is **set**, not appended: whatever the client sent is thrown away. |
| `proxy_set_header X-Forwarded-Proto $scheme;` | Tell the backend whether the browser used `http` or `https` (matters in stage 2). |
| `proxy_set_header X-Request-ID $request_id;` | The id that ties both logs together (section 9). |
| `proxy_connect_timeout 5s; proxy_send_timeout 30s; proxy_read_timeout 30s;` | If the backend does not answer, the browser gets an error (`502`/`504`) instead of waiting forever. |

### 5.4 `todo.conf` → `/etc/nginx/sites-available/todo`

It holds two `server { }` blocks. A `server` block describes one "site".

**The catch-all:**

```nginx
server {
    listen 127.0.0.1:8080 default_server;
    server_name _;
    return 444;
}
```
`listen 127.0.0.1:8080` means: accept connections on port 8080, **only from this computer**. `default_server` means: use this block for requests that match no other block, that is, requests for any host name except ours. `return 444;` is a special Nginx code that closes the connection without answering. Scanners that try the IP address, or a wrong name, learn nothing, not even that Nginx runs.

**Our site:**

```nginx
server {
    listen 127.0.0.1:8080;
    server_name todo.localhost;
    root /var/www/todo/current;
    index index.html;
```
This block answers only for `todo.localhost`. `root` is the folder files are taken from. `current` is a symbolic link (a shortcut) that points at the newest release (section 6).

```nginx
    access_log /var/log/nginx/todo.access.log todo_json;
    error_log  /var/log/nginx/todo.error.log warn;
    client_max_body_size 16k;
```
Where the logs go (section 9). A request body over 16 kB gets `413 Payload Too Large` from Nginx directly. The backend has the same limit (`MAX_BODY_BYTES`); two walls are better than one, and Nginx's is cheaper.

```nginx
    location ~ /\. { return 404; }
```
A `location` chooses what happens for matching paths. `~` means "regular expression"; `/\.` matches any path containing `/.` (a hidden file such as `/.env` or `/.git/config`). They get `404` and never reach the disk or the backend. This is a safety net: if a secret file ever lands in the web folder by mistake, it still cannot be downloaded.

```nginx
    location ~ ^/api/v1/auth/(login|register)$ {
        limit_req zone=todo_auth burst=20 nodelay;
        include snippets/todo-proxy.conf;
        include snippets/todo-headers.conf;
    }
```
The exact paths `/api/v1/auth/login` and `/api/v1/auth/register`. `limit_req` switches on the `todo_auth` limit; `burst=20` lets a client exceed the average briefly by up to 20 requests (so a real person who mistypes a few times is not blocked), and `nodelay` means those burst requests are served at once rather than slowed down. After the burst is used up, requests get 429 until the allowance refills. `include` pastes in the shared snippet files.

```nginx
    location /api/ { include snippets/todo-proxy.conf; include snippets/todo-headers.conf; }
```
All other API paths go to the backend, without the stricter limit. When several locations match, Nginx prefers the regular expression above for login/register, and the longest plain prefix for the rest.

```nginx
    location /assets/ {
        gzip on;  gzip_types text/css application/javascript text/javascript image/svg+xml;
        gzip_min_length 1024;
        try_files $uri =404;
        add_header Cache-Control "public, max-age=31536000, immutable" always;
        include snippets/todo-headers.conf;
    }
```
The files Vite builds (`/assets/index-5UAE8RtY.js`) have a **hash of their content in the name**. A new build produces new names, so an old name never changes content, which means a browser may keep it for **a year** (`max-age=31536000` seconds) without asking again (`immutable`). `gzip on` compresses text files before sending; a 225 kB script becomes about 70 kB. We only compress static files: compressing API answers that contain secrets can leak them through the *BREACH* attack. `try_files $uri =404` means: serve the file if it exists, otherwise answer 404.

```nginx
    location / {
        gzip on;  gzip_types text/css application/javascript;
        try_files $uri /index.html;
        add_header Cache-Control "no-cache" always;
        include snippets/todo-headers.conf;
    }
```
Everything else. `try_files $uri /index.html` is the **SPA fallback**: if no such file exists (for example someone reloads at `/anything`), send `index.html`, and React works out what to show. `no-cache` means "you may store it, but ask Nginx every time whether it changed" (a cheap `304 Not Modified` if not). `index.html` is the one file whose name never changes, so it must never be kept blindly, otherwise visitors would not see a new release. (HTML is always compressed by Nginx when `gzip on`, so `text/html` is deliberately not in `gzip_types`; listing it gives a warning.)

**A gotcha worth remembering:** `add_header` lines are *not* inherited into a block that has its own `add_header`. That is why every `location` includes `todo-headers.conf` itself instead of relying on a setting at `server` level.

### 5.5 `install.sh`, `deploy-frontend.sh`, `smoke-test.sh`

All three begin with `set -euo pipefail`: stop at the first error, treat unset variables as errors, and fail if any command in a pipe fails. `shellcheck` (a checker for shell scripts) reports no problems in any of them.

## 6. Publishing the frontend (releases, rollback)

`deploy-frontend.sh` does this:

1. `npm run build` in `frontend/`, which creates the folder `dist/`.
2. Copies `dist/` to `/var/www/todo/releases/<date-time>` (for example `20261215123919`) with `sudo`. The folders are owned by root, so nobody, not even a hacked web server, can change the published files.
3. Points the symlink `/var/www/todo/current` at the new release. It creates the new link under a temporary name and then renames it over the old one (`mv -T`), and rename is **atomic**: at no instant is there a missing or half-copied site.
4. Keeps the newest **3** releases and deletes older ones.

Why `/var/www` and not your home folder? The Nginx worker runs as user `www-data`, who cannot read inside `~/Desktop`. And a web server should not be able to read your home folder at all.

**Rollback** (the new release is broken, go back):

```bash
ls /var/www/todo/releases                      # newest is last
sudo ln -sfn /var/www/todo/releases/<older-name> /var/www/todo/current
```
`ln -sfn` re-points the link. No Nginx restart is needed; the next request already reads the old release. This is why keeping three releases is useful.

**Why not copy over the old files directly?** In the middle of the copy a visitor would get `index.html` that mentions a script file that does not exist yet. Releases plus a switch avoid that. This idea ("release folders + symlink") is used by real deployment tools too.

## 7. Rate limiting: two layers

Both layers protect login and register, and they are intentionally different:

| | Nginx | Backend |
|---|---|---|
| Limit | about 30/min per address, burst 20 | 10 attempts per 60 s, per path and address |
| Answer | `429` with a small **HTML** page | `429` with a **JSON** problem document |
| Cost per rejected request | almost nothing | Python runs, but still before the Argon2 hash |
| Survives a backend restart | yes (Nginx keeps running) | no (counters are in memory) |

The backend's limit is stricter, so a normal user hits it first (with a message the page can show). The Nginx limit is the safety net against floods, because every real login attempt costs the backend about 0.1 s of work on purpose (that is what makes password guessing slow).

We tested it: 30 rapid failed logins gave seven `401` (wrong password), then JSON `429` from the backend, and after about 21 attempts, HTML `429` from Nginx.

## 8. The real client address and why `X-Forwarded-For` is dangerous

The backend's rate limiter counts attempts *per client address*. Behind a proxy, every request comes from `127.0.0.1` (Nginx), so without help all users would share one counter. Nginx therefore passes the real address in a header, `X-Forwarded-For`.

The danger: a header is just text that **anyone** can send. If the backend believed any `X-Forwarded-For`, an attacker would send a new fake address with every request and never be limited.

Two protections work together:

1. Nginx **overwrites** the header (`proxy_set_header X-Forwarded-For $remote_addr`), so a client's value never reaches the backend.
2. The backend only reads that header from addresses in `TRUSTED_PROXY_IPS` (here `127.0.0.1`). A request from anywhere else is taken at face value.

We verified both: a request with `X-Forwarded-For: 6.6.6.6` through Nginx was logged by the backend as `127.0.0.1`; and sending the header straight to port 8000 from the same computer (a trusted address) *is* believed. That second fact is the reason the backend must listen only on `127.0.0.1`: if port 8000 were open to the network, anyone could reach it and be trusted as "Nginx".

## 9. Logs: reading them, following one request

| Log | Where | Format |
|---|---|---|
| Nginx access | `/var/log/nginx/todo.access.log` | JSON per line |
| Nginx errors (including rate-limit rejections) | `/var/log/nginx/todo.error.log` | text |
| Backend | the terminal where `python3 main.py` runs | JSON per line |

An Nginx access line:

```json
{"time":"2026-12-15T12:40:29+05:30","client":"127.0.0.1","request_id":"9bb1a5ed991caa93b3bffba03153ff78","method":"GET","path":"/api/v1/auth/me","status":401,"bytes":140,"duration_s":"0.003","upstream_s":"0.003"}
```

`upstream_s` is how long the backend took. Empty means the backend was not involved (a static file, a 429, a 413). The same `request_id` appears in the backend log, so you can follow one request through both:

```bash
sudo tail -n 5 /var/log/nginx/todo.access.log
# copy a request_id, then search the backend output for it
```

Useful commands:

```bash
sudo tail -f /var/log/nginx/todo.access.log        # live (Ctrl+C to stop)
sudo grep '"status":429' /var/log/nginx/todo.access.log
sudo grep 'limiting requests' /var/log/nginx/todo.error.log
sudo journalctl -u nginx -n 30                      # start/stop messages
```

**Log rotation** needs nothing from us: Ubuntu's package already installs `/etc/logrotate.d/nginx`, which rotates everything matching `/var/log/nginx/*.log` daily, keeps 14, and compresses. Our two log files live in that folder, so they are covered.

**Privacy note:** the access log holds client addresses, so treat it as personal data. It contains no passwords, cookies or query strings.

## 10. Security headers and the CSP

Each answer carries these headers (from `todo-headers.conf`):

| Header | Effect |
|---|---|
| `X-Content-Type-Options: nosniff` | The browser must obey the stated file type and not guess. Stops a text file being run as a script. |
| `X-Frame-Options: DENY` | Our page cannot be shown inside another site's frame (clickjacking). |
| `Referrer-Policy: no-referrer` | The browser does not tell other sites which page you came from. |
| `Permissions-Policy: camera=(), microphone=(), geolocation=()` | The page may not use these features, even if injected code asks. |
| `Content-Security-Policy` | A whitelist of what the page may load and do. |

The CSP in full:

```
default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:;
connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self';
frame-ancestors 'none'
```

In plain words: scripts, styles and requests may only come from our own address; no plugins; nobody may embed us; forms may only submit to us. The key effect: **even if an attacker managed to inject a `<script>` tag into the page (XSS), the browser would refuse to run it**, because inline scripts and other sites' scripts are not on the list. This is the second wall behind React's own escaping. It works because our frontend has no inline scripts and no inline styles. We checked in a real browser: the page loads, and registering, adding, ticking and deleting a todo all work with zero CSP violations in the console.

You can see the headers yourself:

```bash
curl -si --resolve todo.localhost:8080:127.0.0.1 http://todo.localhost:8080/ | head -20
```
(`--resolve` is only needed for curl; browsers know `.localhost` names by themselves.)

## 11. Try it yourself (practice)

**A. Watch a request travel.** In one terminal: `sudo tail -f /var/log/nginx/todo.access.log`. In the browser, reload http://todo.localhost:8080 and log in. Watch the lines appear: first the page and the `/assets/` files, then `/api/v1/auth/me`.

**B. See caching.** Open the browser's developer tools (F12) → **Network** tab → reload. Click the `.js` file and look at **Response Headers**: `Cache-Control: public, max-age=31536000, immutable`. Click `localhost` (the first row): `no-cache`. Reload again and you will see the `.js` file served "from cache" while the page itself asks again.

**C. Trigger the rate limit.**

```bash
for i in $(seq 1 30); do
  curl -s -o /dev/null -w '%{http_code} ' --resolve todo.localhost:8080:127.0.0.1 \
    -H 'Origin: http://todo.localhost:8080' -H 'Content-Type: application/json' \
    -d '{"username":"nobody","password":"not-a-real-password"}' \
    http://todo.localhost:8080/api/v1/auth/login
done; echo
```
You will see `401 ...` then `429 ...`. Wait a minute and try one: `401` again. (This uses a username that does not exist, so it cannot lock out a real account; the limit is by address, not by account.)

**D. A bad config does not break the site.** Make a deliberate typo in the installed copy: `sudo nano /etc/nginx/sites-available/todo` (type `xyz;` on a line by itself), save, then `sudo nginx -t`. It reports the exact line and `test failed`. Because you did not reload, the running site is unaffected. Remove the typo, run `sudo nginx -t` again, then `sudo systemctl reload nginx`. **Always run `nginx -t` before `reload`.** (Edit the copies in `ops/nginx/` and re-run `install.sh` if you want the change to be kept in git.)

**E. Roll back a release.** Run `./deploy-frontend.sh` twice, then `ls /var/www/todo/releases`, then use the rollback command of section 6 to point at the older one and reload the page.

**F. Run the browser test through Nginx.**

```bash
cd ~/Desktop/todo/frontend
E2E_BASE_URL=http://todo.localhost:8080 npm run test:e2e
```
This mode starts nothing and tests the app you are running. Be aware that it uses the **real database**: it creates one user named `e2e_<number>` there. Delete it afterwards if you like (`psql` as `postgres`, `delete from users where username like 'e2e\_%'`; its todos and sessions must go first, see guide 2). Without `E2E_BASE_URL` the test keeps using its own ports and the test database.

## 12. Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| Browser shows "Welcome to nginx" | The sample site is back. Re-run `sudo bash ops/nginx/install.sh` (it removes it). |
| `http://127.0.0.1:8080` shows an empty/"connection reset" page | Expected: wrong host name gets `444`. Use `todo.localhost:8080`. |
| Page loads, but login says "forbidden"/403 | Origin not allowed: `ALLOWED_ORIGINS` in `backend/.env` lacks `http://todo.localhost:8080`; fix, **restart the backend**. |
| `502 Bad Gateway` | Nginx is fine, the backend is not running or listens elsewhere. Start it; check `curl http://127.0.0.1:8000/api/v1/health/live`. |
| `504 Gateway Timeout` | The backend took over 30 s. Check the backend log. |
| `403 Forbidden` from Nginx / blank page | Files unreadable: `ls -l /var/www/todo/current`; re-run `./deploy-frontend.sh`. |
| Backend refuses to start: `trusted_proxy_ips` missing | Step 0 of section 4. |
| Everyone shares one rate limit / log shows `client` always `127.0.0.1` even from other machines | `TRUSTED_PROXY_IPS` missing or the backend is not restarted; or you are testing from this computer only (then `127.0.0.1` is correct). |
| Old page after a new release | The browser kept `index.html`. Hard refresh with Ctrl+Shift+R; `Cache-Control: no-cache` should prevent it, so check the header. |
| `nginx -t` fails | Read the file name and line it prints; fix that line. |
| `deploy-frontend.sh`: "Run as your normal user" | You used `sudo`. Run it without. |
| Port 8080 already in use | `sudo ss -ltnp \| grep 8080` shows which program holds it. |

## 13. Cheat sheet

```bash
sudo bash ops/nginx/install.sh           # install/update configuration
./ops/nginx/deploy-frontend.sh           # build + publish the page
./ops/nginx/smoke-test.sh                # check the whole stack
sudo nginx -t                            # syntax check (always before reload)
sudo systemctl reload nginx              # apply config without dropping connections
sudo systemctl restart nginx             # full restart
systemctl status nginx                   # is it running?
sudo tail -f /var/log/nginx/todo.access.log
```

## 14. What comes in stage 2

Stage 1 is plain HTTP, which is fine on your own laptop (`127.0.0.1` traffic never leaves the machine) and **not fine on any network**: passwords and the session cookie would travel readable. Stage 2 adds:

1. **HTTPS**: first by hand with `openssl` (a self-signed certificate, so you learn what a certificate is), then with `mkcert` (a certificate your browser trusts locally).
2. `COOKIE_SECURE=true` so the session cookie is only ever sent over HTTPS.
3. The `Strict-Transport-Security` (HSTS) header, which tells browsers to never again use plain HTTP for this site.
4. Redirecting HTTP to HTTPS.

Until then: do not put this app on the public internet.
