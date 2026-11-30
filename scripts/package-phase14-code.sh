#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Only tracked source, not local data, credentials or weights.
git archive --format=zip --output "${1:-/tmp/trustshield-phase14-code.zip}" HEAD media-neural media-services
echo "Created source-only archive. Inspect before attaching privately to Kaggle."
