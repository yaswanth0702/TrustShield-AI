#!/usr/bin/env bash
# On an authorized private staging host with Docker and reviewed source.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "${1:-}" != "--approved-private-staging" || ( "$#" != 1 && "$#" != 3 ) ]]; then
  echo "Usage: bash scripts/staging-local.sh --approved-private-staging [BUNDLE_DIR MANIFEST_SHA256]" >&2
  exit 1
fi
export APP_PORT=8080 MEDIA_NEURAL_IMAGE_ENABLED=0 MEDIA_NEURAL_VOICE_ENABLED=0 MEDIA_NEURAL_FACE_ENABLED=0 MEDIA_NEURAL_VIDEO_ENABLED=0
if [[ -d models/media-auth ]] && [[ -n "$(find models/media-auth -type f \( -name '*.active.json' -o -name '*-neural.active' \) -print -quit)" ]]; then echo "Active media registry requires review"; exit 1; fi
bash scripts/init-local.sh
docker compose config --quiet
if [[ "$#" == 3 ]]; then
  override="$(mktemp)"
  trap 'rm -f "$override"' EXIT
  python3 scripts/staging-images.py load "$2" "$3" "$override"
  export COMPOSE_FILE="$PWD/docker-compose.yml:$override"
  docker compose up --no-build --pull never -d --wait --wait-timeout 300
else
  docker compose up --build -d --wait --wait-timeout 300
fi
python3 scripts/release-security.py
python3 scripts/smoke.py
echo "Private loopback staging smoke complete; no public ingress enabled."
