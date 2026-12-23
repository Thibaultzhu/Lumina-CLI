#!/bin/bash
source "$(dirname "$0")/common.sh"
infra up -d --wait
if [ "$MODE" = lumina ]; then
 test -x .local/cli/bin/lumina || { echo "Install CLI first"; exit 1; }
 if ! infra exec -T postgres psql -U lumina -Atc "select datname from pg_database where datname='lumina_live'" | grep -q lumina_live; then
   infra exec -T postgres createdb -U lumina lumina_live
 fi
fi
alembic -c backend/alembic.ini upgrade head
python -m app.registry
python scripts/services.py up
