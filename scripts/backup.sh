#!/bin/bash
source "$(dirname "$0")/common.sh"
db="${PG_DATABASE:-lumina}"
dir=".local/backup/$db-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$dir"
infra exec -T postgres pg_dump -Fc -U lumina "$db" > "$dir/database.dump"
infra exec -T postgres pg_restore --list < "$dir/database.dump" > "$dir/catalog.txt"
tar -czf "$dir/media.tgz" -C .local/data "$MODE"
echo "Backup at $dir. Keep .env SECRET in a separate protected location."
