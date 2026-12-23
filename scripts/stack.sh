#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
mode=${STACK_MODE:-mock}
case "$mode" in mock|lumina) ;; *) echo 'Use mock or lumina'; exit 1;; esac
project=${STACK_PROJECT:-lumina-standalone-$mode}
[[ "$project" =~ ^[a-z0-9][a-z0-9_-]*$ ]] || exit 1
dir=".local/stacks/$project"
mkdir -p "$dir"
export STACK_MODE="$mode" GATEWAY_ENV_FILE="$dir/.env"
if [ ! -e "$GATEWAY_ENV_FILE" ]; then
  (cd "$dir" && cp ../../../.env.example .env.example && python3 ../../../scripts/init-env.py)
  echo "STACK_MODE=$mode" >>"$GATEWAY_ENV_FILE"
fi
grep -qx "STACK_MODE=$mode" "$GATEWAY_ENV_FILE" || { echo 'Use a separate project for each mode'; exit 1; }
stack(){ docker compose --env-file "$GATEWAY_ENV_FILE" -p "$project" --profile "$mode" "$@"; }
stack config -q
case "${1:-up}" in
  init) echo "Configure $GATEWAY_ENV_FILE";;
  up)
    stack build "api-$mode" web
    stack up --no-build -d --wait --wait-timeout 200
    stack exec -T "api-$mode" curl -fsS http://127.0.0.1:8000/ready
    echo
    if [ ! -s "$dir/admin" ]; then
      stack exec -T "api-$mode" cat ".local/admin-$mode" >"$dir/admin"
    fi
    echo "Local web endpoint: http://$(stack port web 8080)"
    echo "Initial password saved privately in $dir/admin";;
  stop|ps) stack "$1";;
  *) echo 'Usage: scripts/stack.sh [init|up|ps|stop]'; exit 1;;
esac
