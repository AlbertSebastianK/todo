#!/usr/bin/env bash
# Quick checks that Nginx, the page and the backend work together.
# The backend must be running (python main.py). Run as your user:
#   ./smoke-test.sh
set -uo pipefail

host=todo.localhost
port=8080
base="http://$host:$port"
curl_opts=(--silent --max-time 10 --resolve "$host:$port:127.0.0.1")
origin="Origin: $base"
failed=0

check() { # check NAME EXPECTED ACTUAL
    if [[ $3 == *"$2"* ]]; then
        printf 'ok    %s\n' "$1"
    else
        printf 'FAIL  %s\n        wanted: %s\n        got:    %s\n' "$1" "$2" "$3"
        failed=1
    fi
}

headers=$(curl "${curl_opts[@]}" -i "$base/")
check "page is served" "HTTP/1.1 200" "$headers"
check "page is not cached" "Cache-Control: no-cache" "$headers"
check "content security policy" "Content-Security-Policy: default-src 'self'" "$headers"
check "nosniff header" "X-Content-Type-Options: nosniff" "$headers"
check "version hidden" "Server: nginx"$'\r' "$headers"

check "unknown path gives the page" "HTTP/1.1 200" "$(curl "${curl_opts[@]}" -i "$base/some/page")"
check "missing asset is 404" "HTTP/1.1 404" "$(curl "${curl_opts[@]}" -i "$base/assets/none.js")"
check "hidden files are refused" "HTTP/1.1 404" "$(curl "${curl_opts[@]}" -i "$base/.env")"

check "api: live" '"status":"ok"' "$(curl "${curl_opts[@]}" "$base/api/v1/health/live")"
check "api: ready" '"status":"ok"' "$(curl "${curl_opts[@]}" "$base/api/v1/health/ready")"
check "api: login is checked (origin accepted)" "HTTP/1.1 401" \
    "$(curl "${curl_opts[@]}" -i -H "$origin" -H 'Content-Type: application/json' \
        -d '{"username":"nobody","password":"not-a-real-password"}' "$base/api/v1/auth/login")"
check "api: other origins refused" "HTTP/1.1 403" \
    "$(curl "${curl_opts[@]}" -i -H 'Origin: http://evil.example' -H 'Content-Type: application/json' \
        -d '{"username":"nobody","password":"not-a-real-password"}' "$base/api/v1/auth/login")"
check "api: request id is shared" "x-request-id:" "$(curl "${curl_opts[@]}" -i "$base/api/v1/health/live" | tr "[:upper:]" "[:lower:]")"

big=$(head -c 20000 /dev/zero | tr '\0' 'a')
check "too-large body is 413" "HTTP/1.1 413" \
    "$(curl "${curl_opts[@]}" -i -H "$origin" -H 'Content-Type: application/json' -d "$big" "$base/api/v1/auth/login")"

curl --silent --max-time 5 "http://127.0.0.1:$port/" >/dev/null
check "wrong host name gets no answer (curl exit 52)" "52" "$?"

exit $failed
