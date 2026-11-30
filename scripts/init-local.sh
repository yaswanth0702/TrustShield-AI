#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
mkdir -p models
# The read-only bind mount is accessed by container UID 10001 on Linux.
# Allow lookup of known filenames without granting listing or file access.
chmod a+x models
command -v openssl >/dev/null || { echo "openssl is required" >&2; exit 1; }
if [[ ! -f .env ]]; then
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
if ! grep -Eq '^SCAN_HMAC_SECRET=[0-9a-fA-F]{64}$' .env; then
  if grep -q '^SCAN_HMAC_SECRET=' .env; then
    echo "SCAN_HMAC_SECRET exists but is invalid; fix it without rotating a valid key." >&2
    exit 1
  fi
  printf '\nSCAN_HMAC_SECRET=%s\n' "$(openssl rand -hex 32)" >> .env
  echo "Added local scan fingerprint key."
fi
if ! grep -Eq '^AUTH_JWT_SECRET=[0-9a-fA-F]{64}$' .env; then
  if grep -q '^AUTH_JWT_SECRET=' .env; then
    echo "AUTH_JWT_SECRET exists but is invalid." >&2
    exit 1
  fi
  printf '\nAUTH_JWT_SECRET=%s\n' "$(openssl rand -hex 32)" >> .env
  echo "Added local JWT signing key."
fi
if ! grep -Eq '^ASYNC_INPUT_KEY=[0-9a-fA-F]{64}$' .env; then
  if grep -q '^ASYNC_INPUT_KEY=' .env; then
    echo "ASYNC_INPUT_KEY exists but is invalid." >&2
    exit 1
  fi
  printf '\nASYNC_INPUT_KEY=%s\n' "$(openssl rand -hex 32)" >> .env
  echo "Added local async encryption key."
fi
if ! grep -Eq '^GRAPH_PASSWORD=[0-9a-fA-F]{48}$' .env; then
  if grep -q '^GRAPH_PASSWORD=' .env; then
    echo "GRAPH_PASSWORD exists but is invalid." >&2
    exit 1
  fi
  printf '\nGRAPH_PASSWORD=%s\n' "$(openssl rand -hex 24)" >> .env
  echo "Added local graph database password."
fi
echo "Next: docker compose up --build -d --wait --wait-timeout 240"
