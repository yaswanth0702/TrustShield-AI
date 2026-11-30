#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# -ne 4 || "$4" != "--license-reviewed" ]]; then
  echo "Usage: bash scripts/train-media-neural.sh TASK DATASET_DIR RUN_ID --license-reviewed" >&2; exit 2
fi
task="$1"; input="$2"; run="$3"
[[ "$run" =~ ^[a-zA-Z0-9_-]+$ ]] || { echo "Invalid run ID" >&2; exit 2; }
case "$task" in
 image_generated) dataset="CIFAKE reviewed local benchmark"; license="Original CIFAKE terms reviewed" ;;
 synthetic_voice) dataset="ASVspoof 2019 LA reviewed local benchmark"; license="Original ASVspoof terms reviewed" ;;
 face_manipulation|video_manipulation)
   dataset="$MEDIA_DATASET_NAME"; license="$MEDIA_DATASET_LICENSE" ;;
 *) echo "Unknown task" >&2; exit 2 ;;
esac
[[ -d "$input" && -f "$input/manifest.csv" ]] || { echo "Prepared manifest missing: $input/manifest.csv" >&2; exit 2; }
[[ -x .venv-media/bin/python ]] || { echo "Run bash scripts/setup-media-neural.sh first" >&2; exit 2; }
export PYTORCH_ENABLE_MPS_FALLBACK=1
set --
if [[ "$task" == synthetic_voice && "${NEURAL_VOICE_V2:-1}" == 1 ]]; then set -- --voice-v2; fi
.venv-media/bin/python media-neural/train.py --task "$task" --root "$input" --manifest "$input/manifest.csv" \
  --output "models/media-neural/$task-$run" --dataset "$dataset" --license "$license" --license-reviewed \
  --epochs "${NEURAL_EPOCHS:-15}" --batch "${NEURAL_BATCH:-16}" --device "${NEURAL_DEVICE:-auto}" "$@"
