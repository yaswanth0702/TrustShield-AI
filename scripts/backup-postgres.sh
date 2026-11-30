#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
[[ "$#" == 1 ]] || { echo "Specify absolute new backup file outside repository"; exit 1; }
dest="$1"
[[ "$dest" == /* && ! -e "$dest" ]] || { echo "Absolute unused destination required"; exit 1; }
tmp="$(mktemp "$(dirname "$dest")/.trustshield-backup.XXXXXXXX")"
trap 'rm -f "$tmp"' EXIT
docker compose exec -T db pg_dump -U trustshield -d trustshield -Fc > "$tmp"
docker compose exec -T db pg_restore -l < "$tmp" >/dev/null
ln "$tmp" "$dest"
echo "Backup created; contains private records. Encrypt and restrict storage. Restore drill is separate."
