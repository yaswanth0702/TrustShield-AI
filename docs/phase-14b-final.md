# Phase 14B final integration and acceptance checklist

## Measured local evidence
From operator terminal screenshots, CIFAKE ResNet18: test accuracy 85.65%, recall 85.1%, specificity 86.2%, AUC 95.1638%. Voice v3 (LFCC/log-Mel residual attention CNN, MPS, checkpoint epoch 14): test accuracy 90.6%, precision 97.2286%, recall 84.2%, specificity 97%, F1 90.2465%, AUC 96.8772%, coverage 99.7%. 421 TP, 485 TN, 12 FP, 79 FN, 3 genuine abstentions on 1000 held-out clips. Previous voice accuracy 66.4% on same prepared subset. Both minimum research gates passed; neither is active. The voice validation accuracy 99.5% is higher than test accuracy, and both historical test sets have been seen during development. These are not prospective, independent or production claims.

## Software verification (local)
```bash
cd ~/TrustShield-AI
git pull --ff-only
.venv-media/bin/python -m pip install 'onnx>=1.17,<2' 'onnxruntime>=1.20,<2'
.venv-media/bin/python media-neural/test_neural.py &&
.venv-media/bin/python media-neural/test_voice_v2.py &&
.venv-media/bin/python media-neural/test_onnx_parity.py
docker compose up --build -d --wait --wait-timeout 300
docker compose exec -T media python /app/test_neural_image.py &&
docker compose exec -T media python /app/test_neural_voice.py &&
python3 scripts/phase14-test.py --outage &&
python3 scripts/phase14b-jobs-test.py --outage &&
python3 scripts/smoke.py
```
The ONNX parity test uses random weights in a temporary directory and never creates a deployable model. The default stack does not install ONNX Runtime. New tests not executed by author; the earlier integration tests passed on the operator's Mac.

## Independent evaluation and export
Use independently sourced, licensed benchmarks, not the already examined CIFAKE or ASVspoof subset. Prepare reviewed CSV manifests with path,label,group,split, where label 0=genuine, 1=generated/manipulated, split=test, and group is reviewed source or speaker ID. Each benchmark needs at least 50 clips/images of each class, no overlap with original data, and representative unseen generators/speakers. Images must be normalized to 32x32 PNG/JPEG with consistent transformations for both labels. Voice must be mono PCM16 16 kHz WAV (at least one second of nonsilent audio; first five seconds evaluated). No near-duplicate or cross-dataset speaker-identity guarantee is provided by exact hashes; human review required. Document source versions, original terms, preprocessing, group provenance and exclusions. Keep data local, not in Git. Do not manufacture labels or change thresholds after examining external results.

```bash
.venv-media/bin/python media-neural/export_image.py \
  --candidate models/media-neural/image_generated-v2 \
  --original-root data/media-auth/cifake-neural-v2 \
  --original-manifest data/media-auth/cifake-neural-v2/manifest.csv \
  --external-root data/media-auth/independent-image \
  --external-manifest data/media-auth/independent-image/manifest.csv \
  --external-dataset 'REPLACE with reviewed dataset version' \
  --external-license 'REPLACE with reviewed terms' \
  --registry models/media-auth/neural-image --reviewed-independent-research

.venv-media/bin/python media-neural/export_voice.py \
  --candidate models/media-neural/synthetic_voice-v3 \
  --original-root data/media-auth/asvspoof-neural-v2 \
  --original-manifest data/media-auth/asvspoof-neural-v2/manifest.csv \
  --external-root data/media-auth/independent-voice \
  --external-manifest data/media-auth/independent-voice/manifest.csv \
  --external-dataset 'REPLACE with reviewed dataset version' \
  --external-license 'REPLACE with reviewed terms' \
  --registry models/media-auth/neural-voice --reviewed-independent-research
```
Both commands require original data/weight hash parity, test-only independent samples, numerical gate, ONNX graph validation and logit/decision parity. Voice runtime reuses frozen NumPy preprocessing and validation-fitted calibration; scores are not deployment probabilities. Gate is 70% recall and specificity, with at least 50 per class, not production approval. If any gate fails, leave inactive. The new export scripts do not download datasets.

## Explicit local activation, rollback, smoke
Only after independent results and permissions have been reviewed:
```bash
.venv-media/bin/python scripts/manage-neural-model.py image status
.venv-media/bin/python scripts/manage-neural-model.py voice status
# Replace VERSION with each exact successful export version.
.venv-media/bin/python scripts/manage-neural-model.py image activate --version VERSION --reviewed-local-research
.venv-media/bin/python scripts/manage-neural-model.py voice activate --version VERSION --reviewed-local-research
export MEDIA_NEURAL_IMAGE_ENABLED=1 MEDIA_NEURAL_VOICE_ENABLED=1
docker compose up -d --build --wait --wait-timeout 300 media
python3 scripts/phase14b-active-test.py --image PATH_TO_REVIEWED_IMAGE --voice PATH_TO_REVIEWED_WAV
```
Keep flags exported when running future Compose commands. Use one task/flag if only one model passes. Manager verifies bundle and loads CPU graph before atomic pointer replacement. Single local operator only; do not run concurrent registry management. Immutable version directories must be operator-controlled and mounted read-only; hashes are not signatures. Rollback command: replace activate/--version VERSION with rollback and retain --reviewed-local-research. Disable command removes pointer (a separately activated statistical baseline may still run). Unset feature flags and recreate media to disable the neural runtime. The parser runs in an isolated subprocess per request, not a persistent warmed inference server; memory/latency under the existing limits must be measured locally before wider use. Image inference remains restricted to 32x32 inputs. Voice neural inference only supports normalized WAV, not MP3 or video audio. No overall authenticity verdict.

## Still required for full phase acceptance
- [x] Real image and voice training and historical numerical gates (operator reported).
- [x] Media inspection/background jobs and earlier regression/outage tests (operator reported).
- [x] Voice ONNX export/runtime, registry management, parity and active API smoke code.
- [ ] New software tests including ONNX parity on local hardware.
- [ ] Independently sourced labeled image and voice datasets, actual independent evaluation, reviewed export and enabled runtime verification.
- [ ] Licensed face/video training and independent evaluation, using approved FaceForensics++ or another suitable reviewed dataset. Existing EfficientNet-B0 and ResNet18-LSTM training paths are documented in media-neural-training.md. No data access was granted to author; no trained face or video models or neural runtime for those tasks are claimed.
- [ ] Review media latency, memory, false-positive/negative breakdown by generator/codec and deployment scope. Do not enable public model claims from historical metrics.

Phase 14B cannot honestly be declared fully complete while these gates are outstanding. No model files, media archives or paid cloud resources created by this commit.
