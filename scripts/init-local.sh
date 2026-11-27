#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
mkdir -p models
if [[ ! -f .env ]]; then
  command -v openssl >/dev/null || { echo "openssl is required" >&2; exit 1; }
  password="$(openssl rand -hex 24)"
  (set -o noclobber; printf 'POSTGRES_PASSWORD=%s\nAPP_PORT=8080\n' "$password" > .env)
  unset password
  echo "Created local .env (not printed)."
else
  echo "Keeping existing .env and database password."
fi
chmod 600 .env
if grep -q '^POSTGRES_PASSWORD=replace-with-a-local-random-password$' .env; then
  echo "Replace the example password before starting." >&2
  exit 1
fi
echo "Next: docker compose up --build -d --wait --wait-timeout 180"
