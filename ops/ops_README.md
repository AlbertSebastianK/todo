# Operations: Nginx and database backups

Everything in `ops/` runs **on the machine, outside the app code**: the web server in front of the app (Nginx) and the job that protects the data (backups). Both are installed with a script, both are safe to run again, and both are explained in depth in the guides.

| Part | Folder | What it does | Deep guide |
|---|---|---|---|
| Nginx | `ops/nginx/` | Serves the built page, forwards `/api` to the backend, rate-limits login, adds security headers, writes JSON logs | `docs/05-nginx.md` |
| Backups | `ops/backup/` | Hourly check, one verified backup a day, retention, log rotation, restore tools | `docs/04-backups.md` |

How the whole system fits together: `docs/01-overview.md`. Setting up the database, backend and frontend comes **first**: see the root `README.md`.

## Overview

```text
 Browser --> Nginx 127.0.0.1:8080 --/api--> Backend 127.0.0.1:8000 --> PostgreSQL 127.0.0.1:5432
                |                                                          ^
                +-- page files: /var/www/todo/current                      | read only
                                                                           |
 cron (hourly) --> todo-backup (Ubuntu user todo_backup) -- pg_dump -------+
                        |
                        +--> /var/backups/todo/{daily,weekly}
```

| | Nginx | Backups |
|---|---|---|
| Runs as | `root` (master) and `www-data` (workers), under `systemd` | Ubuntu user `todo_backup`, started by cron |
| Starts at boot | Yes | Yes (cron) |
| Configuration | `/etc/nginx/...` (copied from `ops/nginx/`) | `/etc/todo-backup.conf` |
| Logs | `/var/log/nginx/todo.access.log`, `todo.error.log` | `/var/log/todo-backup/backup.log` |
| Log rotation | Ubuntu's `/etc/logrotate.d/nginx`: daily, 14 kept | Our `/etc/logrotate.d/todo-backup`: weekly, 8 kept |
| Data it handles | Published page files in `/var/www/todo` | Dumps in `/var/backups/todo` |
| Install | `sudo bash ops/nginx/install.sh` | `sudo bash ops/backup/install.sh` |

## Before you start

- PostgreSQL, the backend and the frontend are set up as in the root `README.md`, and `backend/.env` exists.
- You can use `sudo`.
- Order: **Nginx first or backups first, either works**; they do not depend on each other. Nginx needs the backend running to be useful. Backups need only PostgreSQL.

---

## Nginx

Address: <http://todo.localhost:8080>. Any other host name (for example `http://127.0.0.1:8080`) gets **no answer, on purpose**.

### Install (once)

**1. Update your real `backend/.env`.** It is not in Git, so it has to be edited by hand:

```bash
cd ~/Desktop/todo/backend
echo 'TRUSTED_PROXY_IPS=127.0.0.1' >> .env
sed -i 's|^ALLOWED_ORIGINS=.*|&,http://todo.localhost:8080|' .env
grep -E '^(ALLOWED_ORIGINS|TRUSTED_PROXY_IPS)=' .env
```

Run the `echo` line only once. `ALLOWED_ORIGINS` must end with `,http://todo.localhost:8080`. These two lines hold no secrets, so printing them is fine.

**2. Check the backend tests:** with the virtual environment active, `pytest` shows `63 passed`.

**3. Install Nginx and the configuration** (project folder):

```bash
cd ~/Desktop/todo
sudo bash ops/nginx/install.sh
```

It installs Nginx if missing, copies the configuration, **disables Nginx's sample "Welcome" site** (and says so), creates `/var/www/todo`, sets safe permissions on our log files, tests the configuration and reloads Nginx. It stops before changing anything running if the configuration has a mistake.

**4. Build and publish the page** (as yourself, **without** `sudo`):

```bash
ops/nginx/deploy-frontend.sh
```

**5. Start the backend** (`python3 main.py` in `backend`, environment active), then check everything:

```bash
ops/nginx/smoke-test.sh          # expect 15 lines starting with "ok", none with FAIL
```

**6. Open <http://todo.localhost:8080>.** You do not start the Vite dev server for this; Nginx is already running as a service.

### Everyday use

| Task | Command |
|---|---|
| Publish a new frontend | `ops/nginx/deploy-frontend.sh` |
| Change the configuration | Edit the file in `ops/nginx/`, then `sudo bash ops/nginx/install.sh` (it tests before reloading) |
| Check everything works | `ops/nginx/smoke-test.sh` |
| Test the configuration | `sudo nginx -t` |
| Apply without dropping connections | `sudo systemctl reload nginx` |
| Is it running? | `systemctl status nginx --no-pager` |
| Live access log (JSON) | `sudo tail -f /var/log/nginx/todo.access.log` |
| Error log (also rate-limit refusals) | `sudo tail -f /var/log/nginx/todo.error.log` |
| Which release is live | `readlink /var/www/todo/current` |
| Roll the page back | `ls /var/www/todo/releases`, then `sudo ln -sfn /var/www/todo/releases/<older> /var/www/todo/current` |

Edit the copies in `ops/nginx/`, never the files in `/etc/nginx` directly: Git cannot see those, and the next install overwrites them.

### Files

| File | Installed as |
|---|---|
| `todo-global.conf` | `/etc/nginx/conf.d/todo-global.conf`: log format, timeouts, rate-limit zone |
| `todo-headers.conf` | `/etc/nginx/snippets/todo-headers.conf`: security headers and CSP |
| `todo-proxy.conf` | `/etc/nginx/snippets/todo-proxy.conf`: how requests reach the backend |
| `todo.conf` | `/etc/nginx/sites-available/todo`, linked from `sites-enabled` |
| `install.sh` | Run with `sudo`; safe to run again |
| `deploy-frontend.sh` | Run as yourself; keeps the newest 3 releases |
| `smoke-test.sh` | Checks page, API, headers, limits and the host rule |

### How it behaves

- Nginx, the backend and PostgreSQL all listen on `127.0.0.1` only.
- The page is a **built** copy of the frontend in root-owned release folders `/var/www/todo/releases/<time>`; `/var/www/todo/current` points at the live one and is switched atomically, so visitors never see a half-copied site.
- Login and register: about 30 requests a minute per address (burst 20) in Nginx, plus the backend's stricter limit of 10 per minute.
- `X-Forwarded-For` and `X-Request-ID` are **set by Nginx**, never taken from the client. The backend believes the first only from `TRUSTED_PROXY_IPS`.
- Request bodies over 16 kB get 413; hidden files such as `/.env` get 404; the version number is hidden.
- Compression is on for static files only, off for the API.
- Our two log files are `www-data:adm`, mode 640 (they contain client addresses).
- This is **plain HTTP**. Do not expose it to a network or the internet before stage 2 (HTTPS).

### Settings

| Setting | Where | Meaning |
|---|---|---|
| `TRUSTED_PROXY_IPS` | `backend/.env` | Addresses whose `X-Forwarded-For` the backend believes (here `127.0.0.1`) |
| `ALLOWED_ORIGINS` | `backend/.env` | Must contain `http://todo.localhost:8080` |
| `rate=30r/m` | `todo-global.conf` | Login and register rate |
| `burst=20` | `todo.conf` | Extra requests allowed at once |
| `client_max_body_size 16k` | `todo.conf` | Largest request body |
| `keep=3` | `deploy-frontend.sh` | Releases kept |

### Undo

To go back to the Vite workflow: `sudo rm /etc/nginx/sites-enabled/todo && sudo systemctl reload nginx`. Nothing else depends on Nginx.

### Nginx troubleshooting

| Symptom | Cause and fix |
|---|---|
| "Welcome to nginx" | Sample site is back: run `install.sh` again |
| `http://127.0.0.1:8080` shows nothing | Expected: use `http://todo.localhost:8080` |
| Page loads, login gives 403 | `ALLOWED_ORIGINS` lacks `http://todo.localhost:8080`; fix `.env`, restart the backend |
| 502 Bad Gateway | Backend is not running |
| Blank page or 403 from Nginx | Run `deploy-frontend.sh` again; check `ls -l /var/www/todo/current` |
| Backend refuses to start, mentions `trusted_proxy_ips` | Step 1 of the install is missing |
| Old page after a release | Hard refresh (Ctrl+Shift+R) |
| `deploy-frontend.sh`: "Run as your normal user" | Run it without `sudo` |
| Port 8080 in use | `sudo ss -ltnp \| grep 8080` |

More in `docs/05-nginx.md`, Part 7.

---

## Database backups

A separate Ubuntu user, `todo_backup`, backs up the `todo` database once a day. It can read the database but not change it, and no password is stored.

### Install (once)

```bash
cd ~/Desktop/todo/ops/backup
sudo bash install.sh
sudo -u todo_backup todo-backup          # first backup
sudo todo-restore-test                   # prove it can be restored
```

If `pg_lsclusters` shows a port other than 5432, first change `PGPORT` in `todo-backup.conf`.

`install.sh` creates the user and its read-only database role, the folders with the right owners, the scripts in `/usr/local/bin`, the cron entry and the logrotate file.

### Everyday use

| Task | Command |
|---|---|
| List backups | `sudo ls -lh /var/backups/todo/daily` |
| Back up now | `sudo -u todo_backup todo-backup --force` |
| Test the newest backup | `sudo todo-restore-test` |
| Read the log | `sudo cat /var/log/todo-backup/backup.log` |
| Check the schedule | `cat /etc/cron.d/todo-backup` |

Run a backup by hand before changing anything important (a migration, a restore).

### Restore

Stop the backend (Ctrl+C), then:

```bash
sudo ls /var/backups/todo/daily
sudo todo-restore /var/backups/todo/daily/FILE_NAME.dump
```

The old database is renamed to `todo_before_restore_...`, not deleted. Remove it once you are sure: `sudo -u postgres dropdb THAT_NAME`.

### How it behaves

- cron runs every hour (minute 17); a backup is taken only if there is none from today, so a laptop that was off catches up.
- Each dump is written as `.partial`, checked with `pg_restore`, and only then renamed into place (**atomic**), so a half-finished or broken dump is never kept.
- Kept: the last 7 days that have backups, and 4 weekly copies. Old ones are removed only after a new one succeeds.
- Only one backup runs at a time (a lock).
- Logs rotate weekly, 8 kept, compressed.

**Limits:** backups are on the same disk as the database, so they do not protect against disk or laptop failure. They are not encrypted and contain password hashes. Copy them elsewhere before relying on them.

### Settings

`/etc/todo-backup.conf` (installed from `ops/backup/todo-backup.conf`, never overwritten by a reinstall):

| Setting | Meaning |
|---|---|
| `DB_NAME` | Database to back up (`todo`) |
| `BACKUP_DIR` | Where backups go (`/var/backups/todo`) |
| `KEEP_DAILY`, `KEEP_WEEKLY` | How many to keep (7, 4) |
| `PGHOST`, `PGPORT` | Local socket folder and port (see `pg_lsclusters`) |

After changing a script in `ops/backup/`, run `sudo bash install.sh` again.

### Files

| File | Installed as |
|---|---|
| `todo-backup` | `/usr/local/bin/todo-backup`: the backup |
| `todo-restore-test` | `/usr/local/bin/todo-restore-test`: restore into a throwaway database and check it |
| `todo-restore` | `/usr/local/bin/todo-restore`: the real restore |
| `todo-backup.conf` | `/etc/todo-backup.conf` |
| `todo-backup.cron` | `/etc/cron.d/todo-backup` |
| `todo-backup.logrotate` | `/etc/logrotate.d/todo-backup` |
| `grants.sql` | Run once by `install.sh`: creates the read-only database role |

### Backup troubleshooting

| Symptom | Cause and fix |
|---|---|
| No backup appears | `sudo cat /var/log/todo-backup/backup.log`; run `sudo -u todo_backup todo-backup --force` and read the error |
| `connection refused` / wrong port | `pg_lsclusters`, fix `PGPORT` in `/etc/todo-backup.conf` |
| `permission denied` for the database | Run `sudo bash ops/backup/install.sh` again (it re-applies the grants) |
| "another backup is running" | Normal if one is in progress; otherwise wait a minute |

More in `docs/04-backups.md`.

---

## Quick checks for both

```bash
systemctl status nginx postgresql cron --no-pager | grep -E "●|Active"
ops/nginx/smoke-test.sh
sudo ls -lh /var/backups/todo/daily | tail -3
sudo todo-restore-test
```

If the first line shows all three `active (running)`, the smoke test shows only `ok` and the restore test passes, the operational side is healthy.