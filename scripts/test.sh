#!/bin/bash
source "$(dirname "$0")/common.sh"
export MODE=mock PG_PORT=25432 REDIS_PORT=26379 API_PORT=28000 WEB_PORT=23000
export TEST_STACK=lumina-spec
testinfra(){ docker compose -p "$TEST_STACK" -f docker-compose.infra.yml "$@"; }
testinfra up -d --wait
trap 'testinfra stop' EXIT
alembic -c backend/alembic.ini upgrade head
python -m pytest -q backend/tests "$@"
