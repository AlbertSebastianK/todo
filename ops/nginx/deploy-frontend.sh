#!/usr/bin/env bash
# Build the React app and publish it. Run as YOUR user, not with sudo:
#   ./deploy-frontend.sh
set -euo pipefail
((EUID != 0)) || { echo "Run as your normal user (it uses sudo itself)." >&2; exit 1; }

project=$(cd "$(dirname "$(realpath "$0")")/../.." && pwd)
web=/var/www/todo
keep=3
release="$web/releases/$(date +%Y%m%d%H%M%S)"

cd "$project/frontend"
npm run build

# 1. Copy the new files next to the old ones.
sudo install -d -m 0755 "$release"
sudo cp -r dist/. "$release/"
sudo chmod -R u=rwX,go=rX "$release"

# 2. Switch over in one step: "current" points at the new folder.
#    A rename is atomic, so a visitor never sees a half-copied site.
sudo ln -sfn "$release" "$web/current.new"
sudo mv -T "$web/current.new" "$web/current"
echo "Published $release"

# 3. Keep the newest few releases, so you can go back (see the guide).
find "$web/releases" -mindepth 1 -maxdepth 1 -type d | sort -r | tail -n +"$((keep + 1))" |
    while read -r old; do
        sudo rm -rf -- "$old"
        echo "Removed old release $old"
    done
