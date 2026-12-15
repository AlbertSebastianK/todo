#!/usr/bin/env bash
# Install Nginx and our configuration. Safe to run again.
#   sudo bash install.sh
set -euo pipefail
((EUID == 0)) || { echo "Run with sudo." >&2; exit 1; }
cd "$(dirname "$(realpath "$0")")"

command -v nginx >/dev/null || apt-get install -y nginx

install -m 0644 todo-global.conf /etc/nginx/conf.d/todo-global.conf
install -m 0644 todo-headers.conf todo-proxy.conf /etc/nginx/snippets/
install -m 0644 todo.conf /etc/nginx/sites-available/todo
ln -sfn /etc/nginx/sites-available/todo /etc/nginx/sites-enabled/todo

# The sample site listens on every address of the computer, on port 80.
if [[ -e /etc/nginx/sites-enabled/default ]]; then
    rm /etc/nginx/sites-enabled/default
    echo "Disabled Nginx's sample site (it is still in sites-available)."
fi

# The folder the frontend is published into (see deploy-frontend.sh).
install -d -m 0755 /var/www/todo /var/www/todo/releases

nginx -t # stops here, before anything changes, if the configuration is wrong
systemctl enable --now nginx
systemctl reload nginx

echo "Installed. Next: ./deploy-frontend.sh, then ./smoke-test.sh"
