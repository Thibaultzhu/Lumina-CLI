#!/bin/bash
set -euo pipefail
umask 077
if [ "$1" = auth ];then exec bash scripts/authorize.sh linux;fi
if [ "$1" = api ];then
  alembic -c backend/alembic.ini upgrade head
  if [ "$MODE" = mock ];then bash scripts/sample.sh;fi
  python -m app.registry
  exec uvicorn app.api:app --host 0.0.0.0 --port 8000 --no-access-log --no-proxy-headers
fi
echo "$1" >/tmp/worker-role
exec python -m app.jobs "$1"
