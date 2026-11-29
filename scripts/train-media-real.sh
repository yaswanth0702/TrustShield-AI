#!/usr/bin/env bash
# Local training only. No paid cloud resources; no automatic model activation.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# -ne 4 || "$4" != "--license-reviewed" ]]; then
  echo "Usage: bash scripts/train-media-real.sh {cifake|asvspoof|face_manipulation|video_manipulation} ARCHIVE_OR_MANIFEST RUN_ID --license-reviewed" >&2
  exit 2
fi
mode="$1"; input="$2"; run="$3"
[[ "$run" =~ ^[a-zA-Z0-9_-]+$ ]] || { echo "Invalid run ID" >&2; exit 2; }
mkdir -p data/media-auth models/media-auth
root="$PWD/data/media-auth"; registry="$PWD/models/media-auth"
# Accept inputs only under ignored dataset directory. Mount data read-only during training.
input="$(python3 -c 'import pathlib,sys; p=pathlib.Path(sys.argv[1]).resolve(); root=pathlib.Path(sys.argv[2]).resolve(); assert p.is_relative_to(root) and p.is_file(), "Input must be inside data/media-auth"; print(p.relative_to(root))' "$input" "$root")"
docker compose build media
common=(--rm --network none --user "$(id -u):$(id -g)" --cpus 2 --memory 3g)
case "$mode" in
  cifake|asvspoof)
    if [[ "$mode" == cifake ]]; then
      task=image_generated; dataset="CIFAKE original train/test subset"; license="CIFAKE author MIT notice; original terms reviewed"
    else
      task=synthetic_voice; dataset="ASVspoof 2019 LA official subset"; license="ODC-By 1.0; accompanying original license terms reviewed"
    fi
    per_class="${MEDIA_PER_CLASS:-100}"
    dest="$mode-$run"
    if [[ ! -e "$root/$dest" ]]; then
      docker run "${common[@]}" -v "$root:/dataset" trustshield-media \
        python /app/prepare_real_benchmark.py "$mode" --archive "/dataset/$input" \
        --output "/dataset/$dest" --per-class "$per_class" --license-reviewed
    else
      # Refuse silent reuse if the input archive or requested subset changed.
      python3 - "$root/$dest/manifest.provenance.json" "$root/$input" "$mode" "$per_class" <<'PY'
import hashlib,json,sys,pathlib
m=json.loads(pathlib.Path(sys.argv[1]).read_text())
h=hashlib.sha256()
with open(sys.argv[2],"rb") as f:
    for b in iter(lambda:f.read(1048576),b""):h.update(b)
if m["archiveSha256"]!=h.hexdigest() or m["mode"]!=sys.argv[3] or m["rows"]!=6*int(sys.argv[4]) or m["fixture"]:
    raise SystemExit("Prepared run differs; choose a new run ID")
PY
    fi
    manifest="$dest/manifest.csv"
    trainroot="/dataset/$dest"
    ;;
  face_manipulation|video_manipulation)
    task="$mode"; dataset="${MEDIA_DATASET_NAME:?Set MEDIA_DATASET_NAME to the exact dataset/version}"; license="${MEDIA_DATASET_LICENSE:?Set MEDIA_DATASET_LICENSE to the reviewed original terms}"
    manifest="$input"; trainroot="/dataset"
    ;;
  *) echo "Unknown mode" >&2; exit 2 ;;
esac
candidate="$task-$run.json"
docker run "${common[@]}" -v "$root:/dataset:ro" -v "$registry:/output" trustshield-media \
  python /app/train_real_authenticity.py --task "$task" --root "$trainroot" --manifest "/dataset/$manifest" \
  --output "/output/$candidate" --dataset "$dataset" --license "$license" --license-reviewed
echo "Candidate: models/media-auth/$candidate (not activated)"
