#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
mkdir -p backups
file="backups/trustshield-$(date -u +%Y%m%dT%H%M%SZ)-$$.dump"
trap 'rm -f "$file"' EXIT
docker compose exec -T db pg_dump -U trustshield -d trustshield -Fc > "$file"
test -s "$file"
# Validate archive contents without changing the running database.
docker compose exec -T db pg_restore --list < "$file" >/dev/null
trap - EXIT
echo "Database backup saved: $file"
