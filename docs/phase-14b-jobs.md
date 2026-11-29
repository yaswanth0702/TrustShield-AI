# Phase 14B follow-up: durable media jobs and dataset preparation

## Background media processing
The immediate media endpoint stays ephemeral. Optional background jobs use Flyway V10 and the existing AES-256-GCM key, with owner/job/type associated data and random nonce. PostgreSQL holds the encrypted bytes and a durable dispatch marker. Kafka topic trustshield.media.request.v1 contains only the job UUID; publication retries until the consumer marks the row ready. A bounded worker decrypts, calls the same isolated parser, and stores a report only if its lease and deadline are current. Duplicate deliveries are harmless. Transient failure retries up to three attempts. Input is removed from active rows at terminal state, expiry or deletion. Deleting a running job fences later completion but does not interrupt an already-running parser. Backend cleanup runs independently of the worker. A complete stack shutdown delays physical cleanup until restart; WAL, snapshots, swap and backups may retain older encrypted data. Reports contain sampled generic evidence, not raw extracted text or QR payload. Jobs expire after 15 minutes; job/report retention 24 hours from submission. 2 pending jobs per account, 16 globally, 100 total rows per owner and 1000 globally; 8 MiB input each. Separate list endpoint returns latest 20 jobs. A replay uses the same UUID key and owner-specific keyed digest; reusing a key with different bytes conflicts. Deletion/retention removal also removes the idempotency record. No extra container or cloud expense. Single local Kafka broker and local quotas are not production availability guarantees.

## Dataset access and preparation
No data archives are included or downloaded by this change. Access and terms must be reviewed by the user; do not accept on another person's behalf. Official ASVspoof 2019 LA archive is 7.6 GB: https://zenodo.org/records/6906306 (LA.zip and LICENSE_text.txt). Original protocols have separate speaker sets for train, dev and eval. GenImage https://github.com/GenImage-Dataset/GenImage has noncommercial terms (see License). FaceForensics++ https://github.com/ondyari/FaceForensics/blob/master/dataset/README.md requires an approved access request. Review original terms before training; no public distribution of restricted datasets or resulting models without appropriate rights.

For ASVspoof: obtain LA.zip from the official page after reviewing terms, verify published MD5 30c98f11d8b2bc21f2c257bfd78bb5c5 for transfer integrity, extract the official LA folder under data/media-auth, preserving protocol and flac directories. Inspect archives before extraction. Then from repository root:

```bash
mkdir -p data/media-auth models/media-auth
docker compose up --build -d --wait --wait-timeout 300
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -v "$PWD/data/media-auth:/dataset" trustshield-media \
  python /app/prepare_authenticity.py --root /dataset --output /dataset/voice-v1.csv \
  --per-class 100 --license-reviewed asvspoof --la /dataset/LA
```

The adapter selects 100 bona fide and 100 spoof files in each of the three official partitions (600 total), with deterministic sampling; retains speaker grouping and converts FLAC to bounded WAV. This is a small baseline subset, not the full challenge benchmark. It checks exact duplicates and refuses short samples, missing files or cross-split speaker overlap rather than silently relabeling them. No output should be published with private media.

For GenImage and FaceForensics++, supply a reviewed CSV for each task with columns path,label,group,split (relative to dataset root; 0 genuine, 1 manipulated; train,validation,test). For GenImage use source-image/derivative groups and keep an unseen generator for separate evaluation. For FaceForensics++ use source video and identity groups, including both source and target identities across manipulated pairs, and preserve official split information. Extract face/image frames offline and keep them in the same group as the source video. A generic adapter validates paths and reviewed group/split separation and samples balanced subsets; it does not derive identity labels from filenames. Use only formats already supported by the app. Example:
```bash
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -v "$PWD/data/media-auth:/dataset" trustshield-media \
  python /app/prepare_authenticity.py --root /dataset --output /dataset/image-v1.csv \
  --per-class 100 --license-reviewed grouped --source /dataset/reviewed-image.csv \
  --task image_generated --dataset "GenImage reviewed local subset"
```
Repeat for face_manipulation and video_manipulation. The grouping input is required; code cannot prove identity separation or license compliance. Record exact source versions and independent evaluation results before activation.

## Training and verification
```bash
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -v "$PWD/data/media-auth:/dataset:ro" -v "$PWD/models/media-auth:/output" \
  trustshield-media python /app/train_authenticity.py \
  --task synthetic_voice --root /dataset --manifest /dataset/voice-v1.csv \
  --output /output/voice-v1.json --dataset "ASVspoof2019 LA official subset" \
  --license "REPLACE with reviewed terms"
```
Replace license placeholder with actual reviewed terms. Do not activate on fixture or weak results. Follow phase-14b.md for manual research-only activation. No automatic activation. Deep learning and independently measured generalization still outstanding; current classifier architecture is a CPU baseline, not a neural deepfake detector.

```bash
cd ~/TrustShield-AI
git pull --ff-only && bash scripts/backup-db.sh
mkdir -p models/media-auth data/media-auth
docker compose config --quiet && docker compose up --build -d --wait --wait-timeout 300
docker compose exec -T media python /app/test_prepare_authenticity.py
docker compose exec -T media python /app/test_authenticity.py
python3 scripts/phase14b-jobs-test.py --outage
python3 scripts/phase14-test.py --outage
python3 scripts/smoke.py && python3 scripts/phase4-test.py
cd frontend
export PATH="$(brew --prefix node@22)/bin:$PATH"
npm run typecheck && npm test
```
Outage tests stop local dependencies. Run only on local preview. Author standalone Java 21 cipher checks passed (max-size binary roundtrip, nonce uniqueness, owner/type binding, tamper rejection and legacy text roundtrip), using Spring annotation stubs. Four Python dataset-preparation unit tests passed, plus an official-layout synthetic FLAC-to-WAV adapter check. Tested cipher and dataset-preparation source blob hashes match this commit. New full Maven build, migration, Docker integration and browser tests not executed by author. Synthetic adapter checks are not real model training. No real datasets or trained models obtained because archive downloads are inaccessible in the author environment. Phase 14B remains open until model data, training, independent validation and runtime tests are confirmed.

## Local verification
Developer screenshot confirms durable acceptance, idempotency, ownership, Kafka and worker recovery, queue bounds, expiry and cancellation, encrypted cleanup, retries and report deletion; core regressions, TypeScript and Playwright passed (12.6 seconds total). Actual model training remains outstanding. See [real benchmark workflow](media-real-training.md).
