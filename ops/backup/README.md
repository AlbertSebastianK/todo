# Database backups

A separate Ubuntu user, `todo_backup`, backs up the `todo` database once a day.
It can read the database but not change it, and no password is stored.

## Install (once)

```bash
cd ops/backup
sudo bash install.sh
sudo -u todo_backup todo-backup          # first backup
sudo todo-restore-test                   # prove it can be restored
```

If `pg_lsclusters` shows a port other than 5432, first change `PGPORT` in
`todo-backup.conf`.

## Everyday use

| Task | Command |
|---|---|
| List backups | `sudo ls -lh /var/backups/todo/daily` |
| Back up now | `sudo -u todo_backup todo-backup --force` |
| Test the newest backup | `sudo todo-restore-test` |
| Read the log | `sudo cat /var/log/todo-backup/backup.log` |

Run a backup by hand before migrating real data.

## Restore

Stop the backend (Ctrl+C), then:

```bash
sudo ls /var/backups/todo/daily
sudo todo-restore /var/backups/todo/daily/FILE_NAME.dump
```

The old database is renamed to `todo_before_restore_...`, not deleted. Remove it
once you are sure: `sudo -u postgres dropdb THAT_NAME`.

## How it behaves

- cron runs every hour; a backup is taken only if there is none from today, so
  a laptop that was off catches up.
- Kept: the last 7 days that have backups, and 4 weekly copies.
- Old backups are removed only after a new one succeeds.
- Logs are rotated weekly, 8 kept.

**Limit:** backups are on the same disk as the database. They do not protect
against disk or laptop failure. They are not encrypted and contain password hashes.

## Settings

`/etc/todo-backup.conf`. After changing a script here, run `sudo bash install.sh`
again; it keeps your existing settings.
