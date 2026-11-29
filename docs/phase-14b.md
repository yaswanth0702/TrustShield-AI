# Phase 14B: experimental authenticity baseline pipeline (partial)

Four binary research classifiers: image_generated, face_manipulation, synthetic_voice, video_manipulation. A CPU-only regularized logistic model learns coefficients from spectral, color, texture and sampled temporal/audio features. This is intentionally a lightweight baseline, not a ViT/CNN or a validated deepfake detector. The face manipulation baseline uses whole-image features, not face localization. Audio uses five seconds of mono PCM and log spectral bands; video samples three frames with pooled features and frame differences, not a temporal neural network. The runtime only loads bounded JSON weights with SHA-256 integrity and an explicit activation gate. A score is uncalibrated, not probability of manipulation. Per-task states: MODEL_NOT_ACTIVE, UNAVAILABLE, INCONCLUSIVE, MANIPULATION_SIGNALS, LIMITED_SIGNALS. Overall authenticity remains NOT_ASSESSED. No score by default; a malformed/missing artifact cannot generate a verdict. Model integrity is not cryptographic publisher authentication; registry is trusted local operator-controlled storage.

## Datasets and preparation
No real dataset or pretrained model was acquired in this change. Use only legally permitted local research data. Examples:
- GenImage: https://github.com/GenImage-Dataset/GenImage ; license https://github.com/GenImage-Dataset/GenImage/blob/main/License (noncommercial terms).
- ASVspoof 2019 Logical Access: https://zenodo.org/records/6906306 ; review original license and protocol.
- FaceForensics++: https://github.com/ondyari/FaceForensics/blob/master/dataset/README.md ; access and use terms apply.

Prepare PNG/JPEG, WAV/MP3, MP4 under data/media-auth/ (not tracked). Convert permitted FLAC audio to WAV offline and preserve speaker/source group metadata. Use short clips under the existing 8 MiB/120 s limits; avoid changing source groups when clipping. One CSV per task with columns path,label,group,split (0 genuine, 1 manipulated/synthetic; split train,validation,test). For images group source image and all derivatives; for voices group by speaker/source utterance; for videos group original and derivatives and prevent identity overlap. Use benchmark-defined splits when applicable; keep unseen generator/codec/source evaluation separate. Code checks group disjointness and exact byte duplicates, not correctness of supplied labels/group identities or near-duplicate leakage. Manually review grouping, licensing, selection bias and cross-domain performance. Synthetic fixtures MUST be marked fixture and never activated. Models are noncommercial local research only where dataset terms allow. Do not deploy to public users based on this gate.

## Training commands
Run from repository root after rebuilding the media service. Use a dedicated offline Docker invocation, mounting only the dataset read-only and output directory writable. The user ID override is for local output ownership, not the running inspection service. Training uses the same bounded sample format as runtime, but offline training is intended only for trusted, reviewed datasets. Maximum 10000 examples per run; no paid API or GPU needed.

```bash
mkdir -p data/media-auth models/media-auth
# Prepare data/media-auth/image.csv and its referenced media first.
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -v "$PWD/data/media-auth:/dataset:ro" \
  -v "$PWD/models/media-auth:/output" \
  trustshield-media python /app/train_authenticity.py \
  --task image_generated --root /dataset --manifest /dataset/image.csv \
  --output /output/image-candidate.json --dataset 'YOUR DATASET VERSION' \
  --license 'YOUR VERIFIED LICENSE'
```
Repeat for other tasks with their own manifests and filenames. Activation is optional, not automatic. Review validation/test counts, accuracy, precision, recall, specificity, F1, coverage and ROC-AUC on scored rows (excluding feature outliers). Fixed low/high score thresholds .25/.75; abstentions counted as misses for recall and specificity. Gate requires at least 50 positives and 50 negatives per holdout and recall/specificity >= .70; this is only a minimum research gate, not production certification. Keep a separate unseen dataset and inspect subgroup results before activation. Use --fixture for artificial test examples.

```bash
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -v "$PWD/models/media-auth:/output" trustshield-media \
  python /app/activate_authenticity.py /output/image-candidate.json \
  --registry /output --reviewed-research-use
```
The service reads the active artifact on each request. To deactivate, remove only the corresponding *.active.json file, keeping candidate artifacts. The media service mount is read-only. No model download or executable deserialization. Do not place private data in tracked files. Existing SMS/URL artifacts untouched.

## Verification
```bash
mkdir -p models/media-auth
docker compose up --build -d --wait --wait-timeout 300
docker compose exec -T media python /app/test_authenticity.py
python3 scripts/phase14-test.py --outage
```
Run frontend typecheck and Playwright afterward. Unit fixtures test dimensions, three-frame extraction, learning, abstention, gating, artifact integrity, AUC and group leakage, not real detector accuracy. Full integration and unit execution are pending until actually run. Durable encrypted multimedia Kafka jobs, stronger neural architectures, frame/face localization, calibrated scores and independent real-world evaluations remain pending; Phase 14B is not closed.

## Local infrastructure verification and remaining work
Developer screenshot confirmed nine healthy services, eight authenticity unit tests passing, media integration and outage recovery, core regressions, TypeScript and one Playwright test (8.5 s). This is not model performance evidence. See [remaining Phase 14B work](phase-14b-jobs.md) for durable media jobs and dataset preparation. Real dataset training, independent evaluation and review remain blocked until licensed files are available locally. No real model is activated.
