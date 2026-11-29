# Real benchmark training (local, research only)

Run after reviewing the original terms. No paid service or GPU required. Models remain inactive unless reviewed and explicitly activated. No external downloads happen inside the training container. Data and models are ignored by Git. Archive preparation and the classifier fit are different steps; no fabricated data or metrics.

## Source archives
- CIFAKE: https://www.kaggle.com/datasets/birdy654/cifake-real-and-ai-generated-synthetic-images ; author terms and required citations: https://github.com/jordan-bird/CIFAKE-Real-and-AI-Generated-Synthetic-Images . Original 32x32 real CIFAR-10 and Stable Diffusion 1.4 generated images. Cite Bird & Lotfi (2024), DOI 10.1109/ACCESS.2024.3356122, and Krizhevsky & Hinton (2009), Learning multiple layers of features from tiny images. CIFAKE is an initial generated-image benchmark, not a face manipulation benchmark. Review the Kaggle and original terms; retain attribution.
- ASVspoof: https://zenodo.org/records/6906306 ; Yamagishi et al., ASVspoof 2019, DOI 10.7488/ds/2555. ODC-By 1.0 plus accompanying LICENSE_text.txt; review both. LA.zip is 7.6 GB, MD5 30c98f11d8b2bc21f2c257bfd78bb5c5. Adapter verifies that checksum, then records SHA-256. No extraction of the entire archive required.
- FaceForensics++: https://github.com/ondyari/FaceForensics/blob/master/dataset/README.md ; approved access and terms required. Prepare identity/source-disjoint reviewed face and video manifests using the earlier grouped adapter. Never substitute generated-object images for face manipulation.

## Commands
```bash
cd ~/TrustShield-AI
git pull --ff-only
mkdir -p data/media-auth models/media-auth
# Download CIFAKE archive from the source page into data/media-auth/cifake.zip.
# Download LA.zip from the official page into data/media-auth/LA.zip.
# If desired, resume the official audio download via curl:
# curl --fail --location --continue-at - --output data/media-auth/LA.zip 'https://zenodo.org/records/6906306/files/LA.zip?download=1'
# Run separately, only after reviewing the terms:
bash scripts/train-media-real.sh cifake data/media-auth/cifake.zip v1 --license-reviewed
bash scripts/train-media-real.sh asvspoof data/media-auth/LA.zip v1 --license-reviewed
```

Default 100 per class per split = 600 per dataset; optional MEDIA_PER_CLASS=300 (1800). CIFAKE uses the original test partition, with validation carved from train. Exact normalized pixel hashes prevent selected duplicates across splits; no verified source-image groups in CIFAKE, so it is not a source-disjoint generalization claim. Audio keeps official speaker-separated train/dev/eval, excludes short/silent samples before feature extraction and removes exact normalized PCM duplicates. Record exclusions and dataset archive hash. A failed preparation leaves no completed dataset directory. If training fails after preparation, rerun the same command with the same archive, sample count and run ID; the archive hash and subset size are checked before reuse. If a candidate already exists, choose a new run ID; existing candidates are never overwritten.

Face and video training once access is granted and reviewed CSV exists (relative paths to data/media-auth):
```bash
export MEDIA_DATASET_NAME='FaceForensics++ exact approved version'
export MEDIA_DATASET_LICENSE='Replace with actual reviewed FaceForensics++ terms'
bash scripts/train-media-real.sh face_manipulation data/media-auth/face-v1.csv v1 --license-reviewed
bash scripts/train-media-real.sh video_manipulation data/media-auth/video-v1.csv v1 --license-reviewed
```
CSV columns path,label,group,split. Group by source and both face identities, and preserve official partition. The code cannot verify the operator's labels/identity grouping.

## Evaluation
Existing 16/24/34 feature logistic models are genuinely fit on benchmark samples. A prespecified threshold grid is selected on validation only. Test data is evaluated after selection; do not repeatedly tune against test. Output JSON contains actual fitted weights, train/validation/test counts, manifest hash, validation/test confusion counts, accuracy, precision, recall, specificity, F1, ROC-AUC on scored rows and coverage. Abstentions count as misses in accuracy and class recall/specificity. Gate requires 50 per class per holdout and at least 70% recall/specificity on both. This minimum is not proof of reliability; evaluate separately on unseen generators, audio codecs, acquisition conditions, identities, and modern attacks. CIFAKE results on tiny images cannot be extrapolated to arbitrary photos. ASVspoof results on eligible clips cannot be extrapolated to all voices. The current models are not CNN/ViT/deep neural classifiers. No automatic activation; use prior reviewed research-only activation command only when independent results warrant it. No real benchmark has been downloaded or trained in author environment due to blocked network; run locally and share printed metrics (not raw data). 

## Software tests
```bash
docker compose build media
docker run --rm --network none trustshield-media python /app/test_real_benchmark.py
```
Fixtures test archive split/label preservation, safe selective extraction, speaker overlap, feature parity and validation threshold selection; not real-world accuracy.
