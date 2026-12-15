# Guide 4: Backups

The most detailed guide, from the basics to writing your own.

## Contents

1. [Why backups, and what they can promise](#1-why-backups-and-what-they-can-promise)
2. [Kinds of backup](#2-kinds-of-backup)
3. [The design at a glance](#3-the-design-at-a-glance)
4. [Linux users and permissions](#4-linux-users-and-permissions)
5. [Logging in to the database without a password](#5-logging-in-to-the-database-without-a-password)
6. [Shell scripting from zero](#6-shell-scripting-from-zero)
7. [The settings file](#7-the-settings-file)
8. [The backup script, block by block](#8-the-backup-script-block-by-block)
9. [Retention](#9-retention)
10. [Cron](#10-cron)
11. [Logs and log rotation](#11-logs-and-log-rotation)
12. [The installer](#12-the-installer)
13. [Restoring](#13-restoring)
14. [Checking and troubleshooting](#14-checking-and-troubleshooting)
15. [Write your own, from the terminal](#15-write-your-own-from-the-terminal)

## 1. Why backups, and what they can promise

Data is lost through mistakes (a `DELETE` without `WHERE`), bugs, bad migrations, disk failure, theft and attacks. A **backup** is a separate copy from an earlier moment.

The database's own durability is not a backup: if you delete a row, it is durably deleted.

Two questions define a backup plan:

| Term | Question | Our answer today |
|---|---|---|
| **RPO**, recovery point objective | How much recent work may be lost? | About a day |
| **RTO**, recovery time objective | How long may getting it back take? | Minutes, by hand |

The **3-2-1 rule**: **3** copies of the data, on **2** different media, **1** somewhere else. We have the data and local backups on **one** disk. That protects against mistakes and bad changes, **not** against losing the laptop or disk. Copying backups to another machine is the most important next step.

And: **a backup is not proven until you have restored it.**

## 2. Kinds of backup

| Kind | What it copies | Good | Bad |
|---|---|---|---|
| **Logical** (`pg_dump`) | The data as instructions to rebuild it | Simple, portable between versions, one database | Slower for huge databases |
| **Physical** (`pg_basebackup`) | The server's data files | Fast for large data | Same major version only |
| **Point in time** (physical + WAL) | Also every change since | Restore to any moment | More to set up |

We use logical backups: right for a small database and the best to learn with.

`pg_dump` takes a **consistent snapshot**: it sees the database as it was when it started, even while the app keeps writing. So there is no need to stop anything.

## 3. The design at a glance

```text
cron (every hour, as todo_backup)
  |
  v
todo-backup
  1. read /etc/todo-backup.conf
  2. take the lock ............ another one running? stop
  3. backup made today? ....... yes: stop quietly
  4. pg_dump  -> todo-....dump.partial
  5. read the whole file back to check it
  6. rename to todo-....dump
  7. add a weekly copy if this week has none
  8. delete backups that are too old
  9. log the result
```

| Project file (`ops/backup/`) | Installed to | Owner and mode |
|---|---|---|
| `todo-backup` | `/usr/local/bin/` | root, 0755 |
| `todo-restore-test`, `todo-restore` | `/usr/local/bin/` | root, 0755 |
| `todo-backup.conf` | `/etc/todo-backup.conf` | root, 0644 |
| `todo-backup.cron` | `/etc/cron.d/todo-backup` | root, 0644 |
| `todo-backup.logrotate` | `/etc/logrotate.d/todo-backup` | root, 0644 |
| `grants.sql` | run once | |
| `install.sh` | run from the project | |

These locations follow Linux custom: `/etc` settings, `/usr/local/bin` your own programs, `/var/backups` backups, `/var/log` logs.

## 4. Linux users and permissions

### Users

Every process runs **as** some user, which decides what it may touch.

| User | Kind |
|---|---|
| `root` | Administrator: may do anything |
| You | A normal user who may use `sudo` |
| `postgres` | System account running the database |
| `todo_backup` | System account for backups only |

A **system account** is for a program, not a person. `todo_backup` has no password, no home folder and the shell `/usr/sbin/nologin`, so nobody can log in as it. Programs can still be run as it:

```bash
id todo_backup                      # its user and group numbers
getent passwd todo_backup           # its account line
sudo -u todo_backup id              # run a command as that user
```

**Why not run the backup as root or as you?** A mistake or a flaw in the script could then delete or read anything. This user can read one database and write two folders.

### Permissions

```text
-rw-------  1  todo_backup  todo_backup  9301  todo-2026-12-15T064950.dump
│└┬┘└┬┘└┬┘
│ │  │  └── others: nothing
│ │  └───── group: nothing
│ └──────── owner: read and write
└────────── type: - file, d directory
```

| Letter | On a file | On a folder |
|---|---|---|
| `r` = 4 | Read it | List names |
| `w` = 2 | Change it | Create and delete files in it |
| `x` = 1 | Run it | Enter it |

Add the numbers for each of owner, group, others: `0700` = owner everything, `0755` = owner everything and others read and run, `0644` = owner read and write, others read, `0600` = owner only.

```bash
chmod 600 file                     # change mode
chown user:group file              # change owner
sudo ls -la /var/backups/todo/daily
```

**umask** removes permissions from new files. `umask 077` removes everything for group and others, so backups are born private.

The scripts are **owned by root** and only runnable by others. If `todo_backup` could edit a script, whoever controlled that account could change what it does; and `todo-restore` runs as root, so editing it would give root access.

## 5. Logging in to the database without a password

A password for a scheduled job has to be stored somewhere. **Peer authentication** avoids that. PostgreSQL offers two ways to connect:

| Way | Address | Check |
|---|---|---|
| Unix socket: a special file used within one computer | `/var/run/postgresql` | `peer`: Linux reports who you are |
| Network | `127.0.0.1:5432` | password |

The kernel tells PostgreSQL the true Ubuntu user of the connecting process, which cannot be faked. If it equals the database role name, access is granted. Hence both are called `todo_backup`.

```bash
sudo -u todo_backup psql -h /var/run/postgresql -d todo -c 'SELECT current_user'
```

### The database rights

`ops/backup/grants.sql`

```sql
-- Read-only database user for backups. Safe to run again.
\set ON_ERROR_STOP on
SELECT 'CREATE ROLE todo_backup LOGIN'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'todo_backup') \gexec

GRANT CONNECT ON DATABASE todo TO todo_backup;
\connect todo
GRANT USAGE ON SCHEMA public TO todo_backup;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO todo_backup;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO todo_backup;
-- Also covers tables that future migrations create.
ALTER DEFAULT PRIVILEGES FOR ROLE todo_owner IN SCHEMA public GRANT SELECT ON TABLES TO todo_backup;
ALTER DEFAULT PRIVILEGES FOR ROLE todo_owner IN SCHEMA public GRANT SELECT ON SEQUENCES TO todo_backup;
```

| Statement | Meaning |
|---|---|
| `SELECT 'CREATE ROLE ...' WHERE NOT EXISTS (...) \gexec` | Produce the command only if the role is missing, then run it |
| `GRANT CONNECT` | May open the database |
| `GRANT USAGE ON SCHEMA` | May look inside the schema |
| `GRANT SELECT ON ALL TABLES` | May read today's tables |
| `ALTER DEFAULT PRIVILEGES FOR ROLE todo_owner` | And tables that future migrations create |

**Idempotent**: running this twice does no harm.

## 6. Shell scripting from zero

A **shell script** is a file of commands. The first line, the **shebang**, says which program runs it.

```bash
#!/usr/bin/env bash
echo "Hello, $USER"
```

```bash
chmod +x hello.sh
./hello.sh
```

### Variables and quoting

```bash
name="my file"          # no spaces around =
echo "$name"            # my file
rm $name                # WRONG: two words, "my" and "file"
rm "$name"              # right
echo '$name'            # single quotes: literally $name
today=$(date +%F)       # keep a command's output
n=$((2 + 3))            # arithmetic
```

**Always quote variables.**

| Form | Meaning |
|---|---|
| `${name}` | Same as `$name`, with clear edges |
| `${name:?message}` | Stop if unset or empty |
| `${1:-}` | First argument, or empty |
| `$1`, `$#`, `$@`, `$*` | First argument, how many, all of them |
| `$?` | Exit status of the last command |
| `$$` | This script's process id |

### Exit status

Every command returns a number: **0 success**, anything else failure. `exit 1` ends your script as failed. Tools such as cron and CI rely on this.

```bash
a && b      # b only if a worked
a || b      # b only if a failed
```

### Conditions, loops, functions

```bash
if [[ -f "$file" ]]; then echo "file"; else echo "no file"; fi

for x in one two; do echo "$x"; done

ls | while read -r line; do echo "got $line"; done

greet() {
    local who=$1          # local: exists only inside
    echo "hi $who"
}
greet Asha
```

| Test | True if |
|---|---|
| `-f p`, `-d p`, `-e p` | p is a file, a folder, exists |
| `==`, `!=` | text equal, not equal |
| `=~` | matches a regular expression |
| `((a > b))` | numbers compare |

### Input and output

Each process has three streams: 0 input, 1 output, 2 errors.

| Syntax | Meaning |
|---|---|
| `> f`, `>> f` | Output to file: replace, append |
| `2> f` | Errors to file |
| `2>&1` | Errors to wherever output goes |
| `< f` | Input from file |
| `>/dev/null` | Discard |
| `a \| b` | Pipe: a's output is b's input |
| `<<'EOF'` ... `EOF` | Here document: the lines become input. Quotes stop `$` expansion |

### Safety switches

```bash
set -e            # stop when a command fails
set -u            # using an unset variable is an error
set -o pipefail   # a pipe fails if any part fails
```

Without them a script carries on after errors, possibly deleting good backups after a failed one. Note that `set -e` ignores failures of commands tested by `if`, `&&` or `||`.

### trap

`trap function EXIT` runs the function however the script ends: the place for cleanup.

### Debugging

```bash
bash -n script          # check syntax without running
bash -x script          # print each command as it runs
shellcheck script       # find common mistakes (sudo apt install shellcheck)
```

## 7. The settings file

`ops/backup/todo-backup.conf`

```bash
# Settings for the backup scripts. Installed as /etc/todo-backup.conf
# No passwords belong here: the backup user logs in by its Ubuntu user name.
DB_NAME=todo
BACKUP_DIR=/var/backups/todo
# How many days and weeks of backups to keep
KEEP_DAILY=7
KEEP_WEEKLY=4
# Local socket, so peer authentication is used. Port: see pg_lsclusters
PGHOST=/var/run/postgresql
PGPORT=5432
```

| Name | Meaning |
|---|---|
| `DB_NAME` | Database to back up |
| `BACKUP_DIR` | Where backups go |
| `KEEP_DAILY`, `KEEP_WEEKLY` | How many to keep |
| `PGHOST` | A folder path means "use the socket" |
| `PGPORT` | PostgreSQL port |

The scripts load it with `source`, which **executes** it as shell code. So only root may edit it: whoever can write it can run commands as the backup user, and as root during restore. That is also why there are no spaces around `=`.

## 8. The backup script, block by block

The whole script first; explanations follow.

`ops/backup/todo-backup`

```bash
#!/usr/bin/env bash
# Back up the todo database. Runs as the todo_backup user.
#   todo-backup          back up, unless there is already a backup from today
#   todo-backup --force  back up now
set -euo pipefail
umask 077

# shellcheck source=todo-backup.conf
source /etc/todo-backup.conf
: "${DB_NAME:?}" "${BACKUP_DIR:?}" "${KEEP_DAILY:?}" "${KEEP_WEEKLY:?}" "${PGHOST:?}" "${PGPORT:?}"
export PGHOST PGPORT
cd / # the backup user cannot read your home folder

log() { printf '%s %s\n' "$(date --iso-8601=seconds)" "$*"; }

# A wrong number here could delete every backup.
for keep in "$KEEP_DAILY" "$KEEP_WEEKLY"; do
    [[ $keep =~ ^[1-9][0-9]*$ ]] || { log "ERROR: KEEP_ values must be 1 or more"; exit 1; }
done

daily="$BACKUP_DIR/daily"
weekly="$BACKUP_DIR/weekly"
mkdir -p "$daily" "$weekly"

exec 9>"$BACKUP_DIR/.lock"
flock -n 9 || { log "another backup is running, skipping"; exit 0; }

if [[ ${1:-} != --force ]] && compgen -G "$daily/$DB_NAME-$(date +%F)T*.dump" >/dev/null; then
    exit 0 # already done today; stay quiet, cron asks every hour
fi

rm -f "$daily"/*.partial
final="$daily/$DB_NAME-$(date +%FT%H%M%S).dump"
partial="$final.partial"

on_exit() {
    local status=$?
    if ((status != 0)); then
        rm -f "$partial"
        log "ERROR: backup failed (exit $status)"
    fi
}
trap on_exit EXIT

pg_dump --no-password --format=custom --file="$partial" "$DB_NAME"
pg_restore --file=/dev/null "$partial" # reads the whole file to check it
mv "$partial" "$final"                 # only complete files get the .dump name

week_file="$weekly/$DB_NAME-$(date +%G-W%V).dump"
[[ -e $week_file ]] || ln "$final" "$week_file"

# Cleanup, reached only after a successful backup.
find "$daily" -maxdepth 1 -name "$DB_NAME-*.dump" -printf '%f\n' |
    sed -E "s/^$DB_NAME-([0-9-]{10})T.*/\1/" | sort -ru | tail -n +"$((KEEP_DAILY + 1))" |
    while read -r day; do
        rm -f "$daily/$DB_NAME-$day"T*.dump
        log "removed daily backups of $day"
    done
find "$weekly" -maxdepth 1 -name "$DB_NAME-*.dump" | sort -r | tail -n +"$((KEEP_WEEKLY + 1))" |
    while read -r old; do
        rm -f "$old"
        log "removed $old"
    done

log "backup ok: $final ($(stat -c %s "$final") bytes)"
```

### Block 1: be strict and private

```bash
set -euo pipefail
umask 077
```

### Block 2: settings

```bash
source /etc/todo-backup.conf
: "${DB_NAME:?}" "${BACKUP_DIR:?}" ...
export PGHOST PGPORT
cd /
```

`:` is a command that does nothing, but its arguments are still evaluated, so `${X:?}` stops the script if `X` is empty. This matters: with an empty `BACKUP_DIR`, later paths would start at `/`. `export` hands the two variables to child programs; `pg_dump` reads them by these names. `cd /` moves out of your home folder, which this user cannot read and `find` would complain about.

### Block 3: logging

```bash
log() { printf '%s %s\n' "$(date --iso-8601=seconds)" "$*"; }
```

Time and message. It prints to the screen; **cron** decides that it goes into a file. That keeps the script useful by hand.

### Block 4: refuse dangerous settings

```bash
for keep in "$KEEP_DAILY" "$KEEP_WEEKLY"; do
    [[ $keep =~ ^[1-9][0-9]*$ ]] || { log "ERROR: ..."; exit 1; }
done
```

The pattern: a digit 1 to 9, then any digits. `0`, `-1` and `abc` are refused. With `KEEP_DAILY=0` the cleanup would delete everything.

### Block 5: the lock

```bash
exec 9>"$BACKUP_DIR/.lock"
flock -n 9 || { log "another backup is running, skipping"; exit 0; }
```

`exec 9>file` opens the file on stream number 9 for the life of the script. `flock` locks it; `-n` means do not wait. If a manual run and cron overlap, the second leaves. The operating system releases the lock when the process ends, even after a crash, so a lock never gets stuck. (The empty `.lock` file staying behind is normal.)

### Block 6: once a day

```bash
if [[ ${1:-} != --force ]] && compgen -G "$daily/$DB_NAME-$(date +%F)T*.dump" >/dev/null; then
    exit 0
fi
```

Read: "if `--force` was not given **and** a file dated today exists, stop". `compgen -G` succeeds if a pattern matches any file; `*` means "anything". It stays silent, or 23 useless lines a day would fill the log. `exit 0` because nothing is wrong.

### Block 7: file names

```bash
rm -f "$daily"/*.partial
final="$daily/$DB_NAME-$(date +%FT%H%M%S).dump"
partial="$final.partial"
```

`todo-2026-12-15T064936.dump`: year, month, day, `T`, time. Sorted as text, they are sorted by date, and cleanup depends on that. Old `.partial` files are removed; safe because we hold the lock.

### Block 8: cleanup if anything fails

```bash
on_exit() {
    local status=$?
    if ((status != 0)); then
        rm -f "$partial"
        log "ERROR: backup failed (exit $status)"
    fi
}
trap on_exit EXIT
```

`$?` must be saved on the very first line, before another command overwrites it.

### Block 9: dump, check, publish

```bash
pg_dump --no-password --format=custom --file="$partial" "$DB_NAME"
pg_restore --file=/dev/null "$partial"
mv "$partial" "$final"
```

| Part | Meaning |
|---|---|
| `--no-password` | Fail rather than wait for someone to type: cron has no keyboard |
| `--format=custom` | PostgreSQL's compressed archive; allows restoring single tables |
| `--file` | Where to write |
| `pg_restore --file=/dev/null` | Decompress and convert the whole archive, discarding the result: proves it is readable |
| `mv` | Renaming within one disk is **atomic**: it happens completely or not at all |

So a file ending `.dump` is always complete. This "write to a temporary name, then rename" pattern is used everywhere in operations.

| Format | Flag | Restore with |
|---|---|---|
| Plain SQL text | `-Fp` | `psql` |
| Custom (ours) | `-Fc` | `pg_restore` |
| Directory | `-Fd` | `pg_restore`, can run in parallel |

A dump does **not** include database users or their passwords; the setup scripts recreate those.

### Block 10: the weekly copy

```bash
week_file="$weekly/$DB_NAME-$(date +%G-W%V).dump"
[[ -e $week_file ]] || ln "$final" "$week_file"
```

`%G-W%V` is year and week number, such as `2026-W51`. The first backup of each week also gets a weekly name. `ln` makes a **hard link**: a second name for the same data. It costs no space, and the data stays until **all** its names are removed. Check with `ls -li`: both show the same first number (the inode).

## 9. Retention

Keeping everything fills the disk; keeping only the latest means a mistake noticed late cannot be undone. We keep **recent days** in detail and **weeks** further back.

```bash
find "$daily" -maxdepth 1 -name "$DB_NAME-*.dump" -printf '%f\n' |
    sed -E "s/^$DB_NAME-([0-9-]{10})T.*/\1/" | sort -ru | tail -n +"$((KEEP_DAILY + 1))" |
    while read -r day; do
        rm -f "$daily/$DB_NAME-$day"T*.dump
    done
```

Follow the data through the pipe:

| Stage | Example output |
|---|---|
| `find` | `todo-2026-12-15T064936.dump` and so on, names only |
| `sed` | `2026-12-15`: `( )` captures the date, `\1` puts it back alone |
| `sort -ru` | Newest first (`-r`), no repeats (`-u`) |
| `tail -n +8` | From line 8 onward: the days beyond the newest 7 |
| `while read` | Delete every file of each of those days |

It counts **days that have a backup**, not days on the calendar. After a month switched off, your last backups are still there. Forced runs on one day count as one day.

The weekly cleanup does the same with whole names. All of it runs only **after** a successful backup.

## 10. Cron

**cron** is a service that runs commands at set times.

`ops/backup/todo-backup.cron`

```bash
# Installed as /etc/cron.d/todo-backup
# Runs every hour; the script only backs up once a day.
SHELL=/bin/sh
PATH=/usr/local/bin:/usr/bin:/bin
17 * * * * todo_backup todo-backup >>/var/log/todo-backup/backup.log 2>&1
```

```text
 17    *     *      *      *      todo_backup    todo-backup >> log 2>&1
  |    |     |      |      |           |              |
minute hour day   month  weekday     user          command
       (0-23)     (1-12) (0-7, Sunday is 0 or 7)
```

| Symbol | Meaning |
|---|---|
| `*` | Every |
| `,` | A list: `1,15` |
| `-` | A range: `9-17` |
| `/` | Steps: `*/15` |
| `@reboot` | Once at start-up |

| Line | Runs |
|---|---|
| `17 * * * *` | Every hour at :17 |
| `0 2 * * *` | Daily at 02:00 |
| `30 9 * * 1-5` | Weekdays at 09:30 |
| `0 0 1 * *` | Monthly |

There are two places for jobs:

| | Your crontab (`crontab -e`) | `/etc/cron.d/` |
|---|---|---|
| Has a user field | No | **Yes** |
| Good for | Personal jobs | Installed software; easy to keep in Git |

Common traps:

- Cron has an almost empty environment. Set `PATH`, or use full paths.
- There is no screen: redirect output, or it is lost.
- A file in `/etc/cron.d` must be owned by root, must not be writable by others, must end with a newline and must have no dot in its name.
- `%` means newline to cron; write `\%`.
- Times are the computer's local time.
- **Missed runs are not caught up.** That is why we run hourly and let the script decide. (The tool `anacron` is another answer.)

```bash
systemctl status cron
journalctl -u cron --since today     # did cron start it?
```

## 11. Logs and log rotation

`>>/var/log/todo-backup/backup.log 2>&1` appends output and errors. The order matters: first point output at the file, then point errors at the same place.

A log grows for ever unless managed. **logrotate**, run daily by Ubuntu, renames and compresses old logs.

`ops/backup/todo-backup.logrotate`

```bash
/var/log/todo-backup/*.log {
    su todo_backup adm
    weekly
    rotate 8
    compress
    delaycompress
    missingok
    notifempty
    create 0640 todo_backup adm
}
```

| Line | Meaning |
|---|---|
| `/var/log/todo-backup/*.log` | Which files |
| `su todo_backup adm` | Act as this user, since the folder is not root's |
| `weekly` | Rotate once a week |
| `rotate 8` | Keep 8 old logs, delete older |
| `compress` | gzip them |
| `delaycompress` | Except the newest old one |
| `missingok` | No error if there is none |
| `notifempty` | Skip empty logs |
| `create 0640 todo_backup adm` | Make a fresh one; the `adm` group may read it |

```text
backup.log -> backup.log.1 -> backup.log.2.gz -> ... -> backup.log.8.gz -> deleted
```

```bash
sudo logrotate -d /etc/logrotate.d/todo-backup    # dry run
sudo logrotate -f /etc/logrotate.d/todo-backup    # force now
sudo zcat /var/log/todo-backup/backup.log.2.gz    # read a compressed one
```

**Logrotate looks after logs; the script looks after backups.** Do not confuse them.

## 12. The installer

`ops/backup/install.sh`

```bash
#!/usr/bin/env bash
# Set up backups. Safe to run again, for example after changing a script.
#   sudo ./install.sh
set -euo pipefail
((EUID == 0)) || { echo "Run with sudo." >&2; exit 1; }
cd "$(dirname "$(realpath "$0")")"

apt_missing=()
for tool in cron logrotate; do
    command -v "$tool" >/dev/null || [[ -x /usr/sbin/$tool ]] || apt_missing+=("$tool")
done
((${#apt_missing[@]} == 0)) || apt-get install -y "${apt_missing[@]}"

id todo_backup >/dev/null 2>&1 ||
    useradd --system --user-group --no-create-home --home-dir /nonexistent \
        --shell /usr/sbin/nologin todo_backup

# Keep an existing config, so your changes survive a reinstall.
[[ -e /etc/todo-backup.conf ]] || install -m 0644 todo-backup.conf /etc/todo-backup.conf
# shellcheck source=todo-backup.conf
source /etc/todo-backup.conf

# root opens the file, so the postgres user needs no access to your home folder.
runuser -u postgres -- env PGHOST="$PGHOST" PGPORT="$PGPORT" psql -X -q -f - <grants.sql

install -d -m 0700 -o todo_backup -g todo_backup "$BACKUP_DIR"
install -d -m 0750 -o todo_backup -g adm /var/log/todo-backup
# Owned by root: the backup user can run these but not change them.
install -m 0755 todo-backup todo-restore-test todo-restore /usr/local/bin/
install -m 0644 todo-backup.cron /etc/cron.d/todo-backup
install -m 0644 todo-backup.logrotate /etc/logrotate.d/todo-backup

echo "Installed. Take the first backup with: sudo -u todo_backup todo-backup"
```

| Line | Meaning |
|---|---|
| `((EUID == 0))` | Are we root? (`EUID` 0) |
| `cd "$(dirname "$(realpath "$0")")"` | Go to the folder this script is in. `$0` is the script's name |
| `apt_missing=()` / `+=` | A list of tools to install |
| `command -v tool` | Is it available? |
| `id todo_backup \|\| useradd ...` | Create the user only if absent |
| `useradd --system --user-group --no-create-home --shell /usr/sbin/nologin` | A locked-down service account with its own group |
| `[[ -e conf ]] \|\| install ...` | Never overwrite your settings |
| `runuser -u postgres -- ... <grants.sql` | Run SQL as `postgres`; root opens the file, since `postgres` cannot read your home |
| `install -d -m 0700 -o U -g G dir` | Make a folder with owner and mode at once |
| `install -m 0755 files dir` | Copy and set mode |

It can be run again after you change a script. Automating setup like this, instead of typing commands by memory, is a core DevOps habit.

## 13. Restoring

### The test: safe at any time

```bash
sudo todo-restore-test            # newest backup
sudo todo-restore-test /var/backups/todo/daily/FILE.dump
```

`ops/backup/todo-restore-test`

```bash
#!/usr/bin/env bash
# Prove a backup can be restored, using a throwaway database.
#   sudo todo-restore-test [FILE]     (newest backup if no FILE)
set -euo pipefail
((EUID == 0)) || { echo "Run with sudo." >&2; exit 1; }

# shellcheck source=todo-backup.conf
source /etc/todo-backup.conf
export PGHOST PGPORT

file=${1:-$(find "$BACKUP_DIR/daily" -maxdepth 1 -name "$DB_NAME-*.dump" | sort | tail -n 1)}
[[ -f $file ]] || { echo "No backup file found." >&2; exit 1; }
file=$(realpath "$file")
cd /

as_postgres() { runuser -u postgres -- "$@"; }

scratch="${DB_NAME}_restore_check_$$"
trap 'as_postgres dropdb --if-exists "$scratch"' EXIT
as_postgres createdb "$scratch"
# root opens the file, so postgres needs no access to the backup folder.
as_postgres pg_restore --exit-on-error --dbname="$scratch" <"$file"

echo "Restored: $file"
as_postgres psql -X -v ON_ERROR_STOP=1 -d "$scratch" -c \
    "SELECT (SELECT version_num FROM alembic_version) AS schema_version,
            (SELECT count(*) FROM users) AS users,
            (SELECT count(*) FROM todos) AS todos"
echo "Restore test passed."
```

It creates a throwaway database, restores into it, shows the schema version and row counts and drops it (the `trap` drops it even on failure). `<"$file"` lets root open the private file and hand it to `postgres`. `--exit-on-error` stops at the first problem.

**Read the numbers.** A restore can succeed and still contain less than you expect.

Do this monthly, and after every change to the database structure.

### The real restore

```bash
# 1. stop the backend (Ctrl+C)
sudo ls /var/backups/todo/daily
sudo todo-restore /var/backups/todo/daily/FILE.dump
# 2. start the backend again
```

`ops/backup/todo-restore`

```bash
#!/usr/bin/env bash
# Replace the database with a backup. The current one is renamed, not deleted.
#   sudo todo-restore FILE      (stop the backend first)
set -euo pipefail
((EUID == 0)) || { echo "Run with sudo." >&2; exit 1; }
[[ $# -eq 1 && -f $1 ]] || { echo "Usage: sudo todo-restore FILE" >&2; exit 1; }

# shellcheck source=todo-backup.conf
source /etc/todo-backup.conf
export PGHOST PGPORT
file=$(realpath "$1")
cd /

as_postgres() { runuser -u postgres -- "$@"; }
sql() { as_postgres psql -X -q -v ON_ERROR_STOP=1 -d postgres "$@"; }

busy=$(sql -Atc "SELECT count(*) FROM pg_stat_activity WHERE datname = '$DB_NAME'")
((busy == 0)) || { echo "$DB_NAME is in use. Stop the backend and try again." >&2; exit 1; }

read -r -p "Replace database '$DB_NAME' with $file? Type yes: " answer
[[ $answer == yes ]] || { echo "Nothing changed."; exit 1; }

stamp=$(date +%Y%m%d%H%M%S)
new="${DB_NAME}_new_$stamp"
old="${DB_NAME}_before_restore_$stamp"

trap 'as_postgres dropdb --if-exists "$new"' EXIT
as_postgres createdb --owner=todo_owner "$new"
as_postgres pg_restore --exit-on-error --dbname="$new" <"$file"
# Rights on the database itself are not part of a backup.
sql -c "REVOKE ALL ON DATABASE $new FROM PUBLIC" \
    -c "GRANT CONNECT ON DATABASE $new TO todo_app, todo_backup"
# Both renames happen together, or neither does.
sql --single-transaction \
    -c "ALTER DATABASE $DB_NAME RENAME TO $old" \
    -c "ALTER DATABASE $new RENAME TO $DB_NAME"
trap - EXIT

echo "Restored. The previous database is kept as $old"
```

1. Refuses while anything is connected.
2. Asks you to type `yes`.
3. Restores into a **new** database, so a failure leaves your current one untouched.
4. Sets who may connect (not stored in a dump).
5. Renames both databases in **one transaction**.

The old database is kept as `todo_before_restore_...`. Delete it only when satisfied: `sudo -u postgres dropdb NAME`.

**Anything added after the backup is not in it.** Also, sessions come back too: a login that existed at backup time, even one since logged out, works again until it expires. To end all logins afterwards:

```bash
sudo -u postgres psql -d todo -c 'DELETE FROM sessions'
```

### If PostgreSQL itself is lost

1. Install PostgreSQL.
2. Run `setup_db.sql` and set the passwords.
3. `sudo bash ops/backup/install.sh`.
4. `sudo todo-restore FILE`.

This needs the backup file to have survived, which is why a copy elsewhere matters.

## 14. Checking and troubleshooting

A backup job that fails silently is the classic disaster. Look regularly:

```bash
sudo ls -lh /var/backups/todo/daily       # is there a recent file of a sensible size?
sudo tail -n 20 /var/log/todo-backup/backup.log
sudo -u todo_backup todo-backup --force   # does it work now?
sudo todo-restore-test                    # can it be restored?
```

| Symptom | Check |
|---|---|
| No new backup | `systemctl status cron`; the log; was the laptop on at :17? |
| `Peer authentication failed` | Ubuntu and role names differ |
| Socket `No such file or directory` | PostgreSQL down, or wrong `PGPORT` (`pg_lsclusters`) |
| `permission denied for table` | Run `sudo bash install.sh` again |
| `Permission denied` on a folder | Check owner and mode with `ls -ld` |
| Disk full | `df -h`, `sudo du -sh /var/backups/todo` |
| To watch each step | `sudo -u todo_backup bash -x /usr/local/bin/todo-backup --force` |

**Still missing:** a copy off this laptop, encryption, and an alert when backups stop.

## 15. Write your own, from the terminal

You will build a second, practice backup from nothing. It uses its own names (`mybackup`, `/var/backups/mytodo`, `my-backup`), so **your real backup is not touched**. Type the commands yourself rather than pasting, and read the output after each.

These assume port 5432. `sudo tee FILE <<'EOF'` writes the lines up to `EOF` into a root-owned file. You can use `sudo nano FILE` instead.

### Step 1: create the Ubuntu user

```bash
sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin mybackup
id mybackup
```

### Step 2: create the database user

```bash
sudo -u postgres psql -c 'CREATE ROLE mybackup LOGIN'
sudo -u postgres psql -c 'GRANT CONNECT ON DATABASE todo TO mybackup'
sudo -u postgres psql -d todo -c 'GRANT USAGE ON SCHEMA public TO mybackup'
sudo -u postgres psql -d todo -c 'GRANT SELECT ON ALL TABLES IN SCHEMA public TO mybackup'
sudo -u postgres psql -d todo -c 'ALTER DEFAULT PRIVILEGES FOR ROLE todo_owner IN SCHEMA public GRANT SELECT ON TABLES TO mybackup'
```

Check that it can read, then that it cannot write (the second command **should fail**):

```bash
cd /
sudo -u mybackup psql -d todo -c 'SELECT count(*) FROM todos'
sudo -u mybackup psql -d todo -c 'DELETE FROM todos' || echo "refused, as it should be"
```

### Step 3: a private folder

```bash
sudo install -d -m 0700 -o mybackup -g mybackup /var/backups/mytodo
sudo ls -ld /var/backups/mytodo
```

### Step 4: back up and restore by hand

Do this before writing any script.

```bash
sudo -u mybackup pg_dump --format=custom --file=/var/backups/mytodo/first.dump todo
sudo -u mybackup pg_restore --list /var/backups/mytodo/first.dump
sudo -u postgres createdb mytodo_check
sudo cat /var/backups/mytodo/first.dump | sudo -u postgres pg_restore --exit-on-error -d mytodo_check
sudo -u postgres psql -d mytodo_check -c 'SELECT count(*) FROM todos'
sudo -u postgres dropdb mytodo_check
```

### Step 5: the smallest script

```bash
sudo tee /usr/local/bin/my-backup >/dev/null <<'EOF'
#!/usr/bin/env bash
pg_dump --format=custom --file="/var/backups/mytodo/todo-$(date +%FT%H%M%S).dump" todo
EOF
sudo chmod 0755 /usr/local/bin/my-backup
sudo -u mybackup my-backup
sudo ls -l /var/backups/mytodo
```

It works, but think: what is left behind if it fails halfway? Who can read the file?

### Step 6: make it safe

```bash
sudo tee /usr/local/bin/my-backup >/dev/null <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
umask 077

dir=/var/backups/mytodo
final="$dir/todo-$(date +%FT%H%M%S).dump"
partial="$final.partial"

log() { echo "$(date --iso-8601=seconds) $*"; }
trap 'status=$?; if ((status != 0)); then rm -f "$partial"; log "FAILED ($status)"; fi' EXIT

pg_dump --no-password --format=custom --file="$partial" todo
pg_restore --file=/dev/null "$partial"
mv "$partial" "$final"
log "ok $final"
EOF
sudo -u mybackup my-backup
```

### Step 7: lock, once a day, cleanup

```bash
sudo tee /usr/local/bin/my-backup >/dev/null <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
umask 077

dir=/var/backups/mytodo
keep=7
final="$dir/todo-$(date +%FT%H%M%S).dump"
partial="$final.partial"

log() { echo "$(date --iso-8601=seconds) $*"; }

exec 9>"$dir/.lock"
flock -n 9 || { log "already running"; exit 0; }

if [[ ${1:-} != --force ]] && compgen -G "$dir/todo-$(date +%F)T*.dump" >/dev/null; then
    exit 0
fi

trap 'status=$?; if ((status != 0)); then rm -f "$partial"; log "FAILED ($status)"; fi' EXIT

pg_dump --no-password --format=custom --file="$partial" todo
pg_restore --file=/dev/null "$partial"
mv "$partial" "$final"

# keep the newest $keep files
find "$dir" -name 'todo-*.dump' | sort -r | tail -n +"$((keep + 1))" |
    while read -r old; do
        rm -f "$old"
        log "removed $old"
    done

log "ok $final"
EOF
sudo -u mybackup my-backup --force
```

This keeps the newest 7 **files**, which is simpler than the real script's 7 **days**.

Test the cleanup with fake old files:

```bash
for day in 01 02 03 04 05 06 07 08 09 10; do
    sudo -u mybackup touch /var/backups/mytodo/todo-2020-01-${day}T000000.dump
done
sudo -u mybackup my-backup --force
sudo ls /var/backups/mytodo
```

`first.dump` stays, because it does not match `todo-*.dump`.

### Step 8: schedule it

```bash
sudo install -d -m 0750 -o mybackup -g adm /var/log/mytodo
sudo tee /etc/cron.d/my-backup >/dev/null <<'EOF'
SHELL=/bin/sh
PATH=/usr/local/bin:/usr/bin:/bin
*/2 * * * * mybackup my-backup --force >>/var/log/mytodo/backup.log 2>&1
EOF
```

This runs every 2 minutes so you can watch it. Wait, then look:

```sh
sudo tail -f /var/log/mytodo/backup.log     # Ctrl+C to stop watching
```

When you have seen it work, change `*/2 * * * *` to `17 * * * *` and remove `--force`.

### Step 9: rotate the log

```bash
sudo tee /etc/logrotate.d/my-backup >/dev/null <<'EOF'
/var/log/mytodo/*.log {
    su mybackup adm
    weekly
    rotate 4
    compress
    missingok
    notifempty
    create 0640 mybackup adm
}
EOF
sudo logrotate -d /etc/logrotate.d/my-backup
```

### Step 10: break it on purpose

Stop your backend, then stop PostgreSQL and run the backup. It should report `FAILED`, leave no `.partial` file and delete nothing.

```sh
sudo systemctl stop postgresql
sudo -u mybackup my-backup --force
sudo ls -a /var/backups/mytodo
sudo systemctl start postgresql
```

### Step 11: challenges

Try these yourself, then compare with `ops/backup/`:

1. Move `dir` and `keep` into `/etc/my-backup.conf`.
2. Refuse to run if `keep` is not 1 or more.
3. Add weekly copies with `ln`.
4. Keep 7 days instead of 7 files.
5. Write `my-restore-test`.

### Step 12: remove the practice setup

```bash
sudo rm -f /etc/cron.d/my-backup /etc/logrotate.d/my-backup /usr/local/bin/my-backup
sudo rm -rf /var/backups/mytodo /var/log/mytodo
sudo -u postgres psql -d todo -c 'DROP OWNED BY mybackup'
sudo -u postgres psql -c 'DROP ROLE mybackup'
sudo userdel mybackup
```

Type the `rm -rf` line exactly: it deletes whole folders without asking.

### Check your understanding

1. Why write to `.partial` first?
2. What would happen without `set -e` if `pg_dump` failed?
3. Why is cleanup the last step?
4. Why do the Ubuntu user and the database role have the same name?
5. Why is a backup on the same disk not enough?
