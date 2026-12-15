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
