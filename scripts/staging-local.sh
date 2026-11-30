#!/usr/bin/env bash
# On an authorized private staging host with Docker and reviewed source.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$#" == 1 && "$1" == "--approved-private-staging" ]] || { echo "Explicit private staging approval required"; exit 1; }
export APP_PORT=8080 MEDIA_NEURAL_IMAGE_ENABLED=0 MEDIA_NEURAL_VOICE_ENABLED=0 MEDIA_NEURAL_FACE_ENABLED=0 MEDIA_NEURAL_VIDEO_ENABLED=0
if [[ -d models/media-auth ]] && [[ -n "$(find models/media-auth -type f \( -name '*.active.json' -o -name '*-neural.active' \) -print -quit)" ]]; then echo "Active media registry requires review"; exit 1; fi
bash scripts/init-local.sh
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 300
python3 scripts/release-security.py
python3 scripts/smoke.py
echo "Private loopback staging smoke complete; no public ingress enabled."
