#!/bin/bash
source "$(dirname "$0")/common.sh"
python scripts/services.py down
if ! compgen -G '.local/*/*.pid' >/dev/null; then infra stop; fi
