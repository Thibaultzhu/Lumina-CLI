#!/bin/bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
umask 077
mkdir -p .local
if [ ! -f .env ]; then python3 scripts/init-env.py; fi
set -a
source .env
if [ "${LIVE:-0}" = 1 ]; then
 MODE=lumina
 PG_DATABASE=lumina_live
 WEB_PORT=13001
 API_PORT=18001
 ACTIVE_LIMIT=1
 CLI_LIMIT=1
 POLL_RPS=1
 SUBMIT_RPS=1
 if [ -f .local/hosts ]; then RESULT_HOSTS=$(cat .local/hosts); fi
fi
PYTHONPATH="$PWD/backend"
set +a
export PATH="$PWD/.venv/bin:$PATH"
infra(){ docker compose -f docker-compose.infra.yml "$@"; }
