# Deferred Phase 14 research: generated images and visual video manipulation

**Status:** This is a retained research plan, not a current release gate. The local inspection milestone is closed under [Phase 14 closeout](phase-14-closeout.md). Actual image and video training, independent evaluation and activation are deferred at the operator's request. Use native Terminal training when resumed; Kaggle remains optional.

Retain SMS/URL models, inspection, OCR/QR and encrypted jobs. Voice and standalone still-face research classifiers deferred; code and reports retained. Neither prior failed candidate is eligible for activation. Prior external accuracy: image 46.5% on 200 GenImage BigGAN samples; voice 38.5% on 200 In-the-Wild clips. Not new measurements.

## Architecture
Image: ImageNet-pretrained EfficientNet-B0, 224x224 input, local high-pass residual branch, JPEG/blur/rescale/noise/flip augmentation. Video: pretrained ResNet18, six uniformly sampled 112x112 frontal face crops, LSTM and temporal mean pooling. OpenCV Haar detection is a limited baseline, not tracking or identity matching. Exactly one detected face per sampled frame. PNG/JPEG min dimension 128; MP4 1–10 seconds; existing 8 MiB upload cap. No WebP, long video, lip sync, voice or arbitrary photo manipulation claims. ONNX CPU runtime remains opt-in. Existing parser timeout and memory limits unchanged.

## Data
Official GenImage https://github.com/GenImage-Dataset/GenImage and terms https://github.com/GenImage-Dataset/GenImage/blob/main/License (noncommercial research plus additional terms). Use full-resolution images, not the previously prepared 32x32 files. FaceForensics++ https://github.com/ondyari/FaceForensics/tree/master/dataset and independent Celeb-DF https://github.com/yuezunli/celeb-deepfakeforensics require access requests. Verify training, cloud processing and derived-artifact permissions first. Private notebooks do not override licenses. If cloud upload is prohibited, train locally.

Prepare reviewed CSV per task: path,label,group,split,domain. Paths relative to data root; 0 genuine, 1 generated/manipulated. Domain accurately identifies generator/version or manipulation method/version, consistent across manifests. Two or more positive training domains, separate positive validation and internal test domains, no shared source groups across splits, 50+ per class per split. Group genuine and derived media by source identity (both source and target identities for videos). Manually review near-duplicates and domain independence; names and hashes cannot prove independence. Fresh external test-only manifest with disjoint source groups and positive domains, 50+ per class. Previously examined BigGAN is not a fresh final test. Avoid class-correlated codec or resolution. Preflight fails on unsupported media; record selection limitations and exclusion rates before training. Unsupported external inputs count as abstentions; AUC uses midpoint scores for these. 10,000 train/validation/test rows total and 3,000 external rows maximum. Existing 70% minimum recall/specificity gate unchanged; 85% accuracy/recall/specificity and 90% AUC are targets, not guaranteed.

## Kaggle
Create private notebook and enable available free GPU. Enable internet only as needed and permitted for pretrained weights/dependencies. No credentials in notebook. On Mac:
```bash
cd ~/TrustShield-AI
git pull --ff-only
bash scripts/package-phase14-code.sh "$HOME/Downloads/trustshield-phase14-code.zip"
```
Import notebooks/phase14-image-transfer.ipynb and notebooks/phase14-video-transfer.ipynb individually. Attach source ZIP privately, plus reviewed data only when allowed. Edit actual input paths and provenance strings, run cells. Save private outputs, reports and weights if allowed. No mid-epoch resume in this initial notebook. After independent review execute export cell. Keep failed models inactive. Do not tune on the external results and reuse them as final evidence.

## Local verification
```bash
cd ~/TrustShield-AI
.venv-media/bin/python media-neural/test_transfer.py &&
.venv-media/bin/python media-neural/test_onnx_parity.py
docker compose up --build -d --wait --wait-timeout 300
docker compose exec -T media python /app/test_transfer_features.py &&
python3 scripts/phase14-test.py --outage &&
python3 scripts/phase14b-jobs-test.py --outage &&
python3 scripts/smoke.py
```
For passing reviewed bundles, copy the version directories into models/media-auth/neural-image or neural-video. Run manage-neural-model.py image/video activate --version EXACT_HASH --reviewed-local-research after checking origin and terms. Set MEDIA_NEURAL_IMAGE_ENABLED=1 and MEDIA_NEURAL_VIDEO_ENABLED=1 only for permitted research. Rebuild media, run scripts/phase14b-active-test.py --image REVIEWED_PNG --video REVIEWED_MP4. Verify latency, memory, out-of-domain behavior and rollback. Disable on errors. No authenticity guarantees or public/commercial approval.

## Acceptance
Code, notebooks and test definitions implemented; new tests, training, dataset/cloud-use permissions, independent metrics, actual activation, enabled API latency/memory remain pending. Voice and standalone face deferred. No new neural model is active. The learned multimedia detectors are not validated until remaining checks pass; the scoped local inspection milestone is closed separately.
