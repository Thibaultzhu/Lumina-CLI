#!/bin/bash
source "$(dirname "$0")/common.sh"
command -v uv >/dev/null || { echo "Install uv first"; exit 1; }
if [ ! -d .venv ]; then uv venv --python python3.12 .venv; fi
uv pip sync backend/requirements.txt
npm --prefix frontend ci
bash scripts/sample.sh
infra up -d --wait
alembic -c backend/alembic.ini upgrade head
python -m app.registry
