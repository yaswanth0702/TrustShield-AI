# Phase 14B improvements

User local v2 evidence: CIFAKE ResNet18 85.65% test accuracy, 85.1% recall, 86.2% specificity, 95.1638% AUC, passed research gate; voice log-Mel CNN 66.4% accuracy, 75.8% recall, 57% specificity, 91.698% AUC, 27.7% abstentions, failed. Neither model active. These are historical balanced benchmark subsets, not independent prospective evaluation.

## Voice v3
New optional architecture (default for shell voice training; NEURAL_VOICE_V2=0 preserves original): two-channel 64-band log-Mel and 64-coefficient LFCC, residual CNN with temporal attention weighted mean/std pooling, training-only noise, bandwidth reduction and amplitude quantization. Quantization is not actual codec compression. Fit monotone logistic score calibration on validation after AUC checkpoint selection; select thresholds on the same validation split with a 10% genuine false-positive cap where feasible. Calibration is not a real-world probability. Test is evaluated once after locking parameters, but prior benchmark has been inspected; use separate independent data for final assessment. No gate relaxation. New candidate directory, previous weights untouched.

```bash
cd ~/TrustShield-AI
git pull --ff-only
.venv-media/bin/python media-neural/test_neural.py &&
.venv-media/bin/python media-neural/test_voice_v2.py
NEURAL_EPOCHS=25 NEURAL_BATCH=8 bash scripts/train-media-neural.sh \
  synthetic_voice data/media-auth/asvspoof-neural-v2 v3 --license-reviewed
```
Uses the existing 3000-sample prepared subset for controlled comparison. Increase training volume later with new training-only samples and unchanged validation/test partitions; do not tune based on already seen test. MPS auto, NEURAL_DEVICE=cpu if unsupported. New training is not performed by author. Face/video data approval still pending.

## Image research inference
Default stack unchanged (no ONNX Runtime install unless opted in). Requires a reviewed independent external image benchmark, not another subset of the already inspected CIFAKE test. Manifest test-only with path,label,group,split; at least 50 per class, exact image size 32x32, reviewed different generators/source groups. Script checks exact file and decoded pixel overlap with original train/validation/test, not near duplicates or identity provenance. No automatic download or approval. Original model weights and dataset hashes checked. ONNX export uses fixed shape and CPU parity on independent samples; original and independent research gates must pass. No public activation on this basis. No arbitrary full-resolution photo predictions; out-of-domain dimensions return inconclusive. Existing spectral model remains selectable if no neural pointer is configured.

```bash
.venv-media/bin/python -m pip install 'onnx>=1.17,<2' 'onnxruntime>=1.20,<2'
.venv-media/bin/python media-neural/export_image.py \
  --candidate models/media-neural/image_generated-v2 \
  --original-root data/media-auth/cifake-neural-v2 \
  --original-manifest data/media-auth/cifake-neural-v2/manifest.csv \
  --external-root data/media-auth/independent-image \
  --external-manifest data/media-auth/independent-image/manifest.csv \
  --external-dataset 'EXACT reviewed external benchmark version' \
  --external-license 'EXACT reviewed terms' \
  --registry models/media-auth/neural-image --reviewed-independent-research
```
Only after review of results and permissions, write the printed version (64 hex characters) into models/media-auth/neural-image/image-neural.active. Enable only for local research:
```bash
MEDIA_NEURAL_IMAGE_ENABLED=1 docker compose up -d --build --wait media
```
The bundle is hash checked and loaded from a read-only, operator-controlled registry. Hashes are integrity checks, not publisher authentication. Model session cached per immutable version; replace by new version, never edit an active bundle. Disable by removing pointer and restarting media with MEDIA_NEURAL_IMAGE_ENABLED=0 (default). Overall authenticity remains NOT_ASSESSED; model scores are uncalibrated, not proof. No image model activated by author. Test normal disabled path with docker compose build media, docker run --rm --network none trustshield-media python /app/test_neural_image.py, then phase14-test.py and phase14b-jobs-test.py. Enabled ONNX build, full runtime, MPS and actual training remain to verify locally. 
