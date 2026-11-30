#!/usr/bin/env bash
# Run against an already started, local TrustShield stack.
set -euo pipefail
cd "$(dirname "$0")/.."

shopt -s nullglob
tests=(extension/tests/*.test.mjs)
if (( ${#tests[@]} == 0 )); then
  echo "No extension tests in this checkout. Check the branch and working tree with git status -sb." >&2
  exit 1
fi

node --test "${tests[@]}"
node --check extension/popup.mjs
if ! docker compose version >/dev/null 2>&1; then
  echo "The remaining checks need Docker Compose and the running TrustShield stack." >&2
  exit 1
fi
python3 scripts/release-security.py
python3 scripts/benchmark-scale.py --rows 100000
python3 scripts/benchmark_async.py --count 10
python3 scripts/smoke.py
echo "Local release checks passed."
