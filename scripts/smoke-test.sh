#!/bin/bash
source "$(dirname "$0")/common.sh"
test "$MODE" = mock
export API_PORT
python scripts/smoke.py
