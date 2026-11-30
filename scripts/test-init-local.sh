#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/scripts"
cp "$root/scripts/init-local.sh" "$tmp/scripts/"
# Exercise an existing Phase 9 configuration without touching the real .env.
printf 'POSTGRES_PASSWORD=fixture-password\nAPP_PORT=8080\nSCAN_HMAC_SECRET=%064d\nAUTH_JWT_SECRET=%064d\n' 1 2 > "$tmp/.env"
cp "$tmp/.env" "$tmp/before"
bash -n "$tmp/scripts/init-local.sh"
bash "$tmp/scripts/init-local.sh" >/dev/null
# The non-root detector needs to traverse the model mount; .env stays owner-only.
python3 - "$tmp" <<'PY'
import pathlib, stat, sys
root = pathlib.Path(sys.argv[1])
assert (root / "models").stat().st_mode & stat.S_IXOTH
assert stat.S_IMODE((root / ".env").stat().st_mode) == 0o600
PY
grep -Eq '^ASYNC_INPUT_KEY=[0-9a-fA-F]{64}$' "$tmp/.env"
grep -Ev '^(ASYNC_INPUT_KEY|GRAPH_PASSWORD)=' "$tmp/.env" | sed '/^$/d' > "$tmp/after"
cmp "$tmp/before" "$tmp/after"
grep -Eq '^GRAPH_PASSWORD=[0-9a-fA-F]{48}$' "$tmp/.env"
cp "$tmp/.env" "$tmp/first"
bash "$tmp/scripts/init-local.sh" >/dev/null
cmp "$tmp/first" "$tmp/.env"
test "$(grep -c '^ASYNC_INPUT_KEY=' "$tmp/.env")" = 1
printf 'ASYNC_INPUT_KEY=invalid\n' > "$tmp/.env"
# Preserve valid existing credentials while testing rejection of a malformed key.
cat "$tmp/before" >> "$tmp/.env"
cp "$tmp/.env" "$tmp/invalid"
if bash "$tmp/scripts/init-local.sh" >/dev/null 2>&1; then
  echo "Invalid encryption key accepted" >&2; exit 1
fi
cmp "$tmp/invalid" "$tmp/.env"
cp "$tmp/first" "$tmp/.env"
sed 's/^GRAPH_PASSWORD=.*/GRAPH_PASSWORD=invalid/' "$tmp/first" > "$tmp/.env"
cp "$tmp/.env" "$tmp/invalid-graph"
if bash "$tmp/scripts/init-local.sh" >/dev/null 2>&1; then
  echo "Invalid graph password accepted" >&2; exit 1
fi
cmp "$tmp/invalid-graph" "$tmp/.env"
echo "PASS: upgrade, graph password and key generation, repeat initialization and malformed secret rejection"
