# Phase 14 external data acquisition and evaluation
Local research only. All prior ONNX fixture and face/video infrastructure tests passed per operator screenshot; they do not validate model accuracy. The actual trained image and voice weights live on the operator's Mac.

## Review before acquisition
GenImage original terms: https://github.com/GenImage-Dataset/GenImage/blob/main/License . The script uses a third-party Arrow repackaging at https://huggingface.co/datasets/nebula/GenImage-arrow, pinned to the resolved revision, downloading only the official BigGAN test leaf rather than the entire dataset. Review repackaging and original noncommercial terms; not a public/commercial deployment license. In-the-Wild source https://huggingface.co/datasets/mueller91/In-The-Wild (author card CC BY-SA 4.0); review original recording rights. The full audio ZIP may require approximately 8 GB download; extraction is bounded to selected members, not full archive. No dataset redistribution via Git.

```bash
cd ~/TrustShield-AI
git pull --ff-only
.venv-media/bin/python -m pip install 'datasets>=3,<5' 'huggingface_hub>=0.30,<2'
.venv-media/bin/python media-neural/test_acquire_external.py
# only after reading terms:
.venv-media/bin/python media-neural/acquire_external.py image --license-reviewed
.venv-media/bin/python media-neural/acquire_external.py voice --license-reviewed
```
Requires native ffmpeg for voice (brew install ffmpeg if missing). Audio download is resumable via .part file. Output: data/media-auth/independent-image and independent-voice, 100 per class by default; deterministic raw candidate ranking then existing normalized preparation. Existing directories are never overwritten. If official upstream repackaging changes schema or archives change, fail and inspect rather than guess labels. See acquisition.json and manifest.provenance.json. Exact duplicates are checked, not semantic/source near duplicates. Review speaker/source overlap against original datasets and license/label provenance before running exporters.

```bash
.venv-media/bin/python scripts/evaluate-phase14.py image --reviewed-independent-research
.venv-media/bin/python scripts/evaluate-phase14.py voice --reviewed-independent-research
python3 scripts/phase14-status.py
```
Run separately so a failed gate does not prevent the other evaluation. Outputs saved under models/media-neural/evaluation-logs; the existing exporters only register successful independently evaluated ONNX bundles. No active pointer changes; do not retune using external results. Explicit approved activation and actual API checks follow phase-14b-final.md.

## Access requests
FaceForensics++: https://github.com/ondyari/FaceForensics/tree/master/dataset ; official request https://docs.google.com/forms/d/e/1FAIpQLSdRRR3L5zAv6tQ_CKxmK4W96tAab_pfBu2EKAgQbeDVhmXagg/viewform .
Celeb-DF: https://github.com/yuezunli/celeb-deepfakeforensics (official download request). Operator must accept dataset terms and supply truthful institutional/purpose information. Do not use unauthorized mirrors. Once approved, follow phase-14-completion.md for reviewed identity-disjoint inventories and training. Face/video datasets are not automatically downloaded. No paid resources needed by this workflow.
