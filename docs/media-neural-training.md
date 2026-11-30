# Neural multimedia candidates

Native PyTorch training, separate from the running media service and its JSON spectral registry. Architectures: ResNet18 with small-image stem for CIFAKE (32x32), 64-bin log-Mel CNN for the first five seconds of speech, EfficientNet-B0 for reviewed face crops (128x128), ResNet18 encoder plus LSTM over six frames of a short video (64x64). All initialize randomly, no pretrained weight download, no claims of accuracy before evaluation. The face model assumes face crops prepared offline and the video model uses sampled whole frames, not face tracking.

## Install and test on the Mac
```bash
cd ~/TrustShield-AI
git pull --ff-only
bash scripts/setup-media-neural.sh
.venv-media/bin/python media-neural/test_neural.py
```
Uses a dedicated virtualenv. MPS auto-detection with CPU fallback for supported operations; use NEURAL_DEVICE=cpu if MPS fails. Video/FLAC/MP3 require native ffmpeg and ffprobe (brew install ffmpeg if missing). Normalized CIFAKE PNG and ASVspoof WAV do not need ffmpeg during native training. Dependencies are version ranges, not a reproducible locked environment; record installed versions for results.

## Prepare real larger subsets
Use the existing archive adapter (after reviewing the dataset terms). Preserve v1 files and previous results; these v2 subsets are benchmark comparisons, not independent new evaluations. The old test partition was already examined, so reserve a separate never-viewed external benchmark for final assessment.
```bash
cd ~/TrustShield-AI
docker compose build media
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -v "$PWD/data/media-auth:/dataset" trustshield-media \
  python /app/prepare_real_benchmark.py cifake --archive /dataset/cifake.zip \
  --output /dataset/cifake-neural-v2 --per-class 1000 --license-reviewed
docker run --rm --network none --user "$(id -u):$(id -g)" \
  -v "$PWD/data/media-auth:/dataset" trustshield-media \
  python /app/prepare_real_benchmark.py asvspoof --archive /dataset/LA.zip \
  --output /dataset/asvspoof-neural-v2 --per-class 500 --license-reviewed
```
The respective totals are 6000 and 3000 balanced samples. CIFAKE holds original test partition separate; audio uses official speaker splits. Subset preparation verifies archive/checksums as before. Avoid re-running into an existing prepared directory.

## Train
```bash
bash scripts/train-media-neural.sh image_generated data/media-auth/cifake-neural-v2 v2 --license-reviewed
bash scripts/train-media-neural.sh synthetic_voice data/media-auth/asvspoof-neural-v2 v2 --license-reviewed
```
Defaults 15 epochs, batch 16, patience 4, validation AUC checkpoint selection. Set NEURAL_EPOCHS, NEURAL_BATCH, NEURAL_DEVICE to configure. Test metrics calculated only after checkpoint and thresholds are selected. If memory is limited use NEURAL_BATCH=4. No resume support for interrupted training; use a fresh candidate name. The outputs are weights.safetensors and report.json under models/media-neural/TASK-RUN. Synthetic fixture output cannot pass the research gate. SHA-256 records actual weights and manifest/media bytes; no automatic activation. Existing raw media and trained baselines are untouched.

## Face/video
After approved access and license review, prepare reviewed CSV with path,label,group,split in a dataset directory as manifest.csv. Source-video and both source/target face identities must be isolated across splits. Crop face images offline using a consistent detector, keeping derivatives in source groups; use short MP4 clips for video (8 MiB max, 1–120 sec). Training verifies exact duplicate bytes and declared group isolation, not ground-truth identity integrity. Set MEDIA_DATASET_NAME and MEDIA_DATASET_LICENSE to exact benchmark terms. Run:
```bash
NEURAL_BATCH=8 bash scripts/train-media-neural.sh face_manipulation data/media-auth/face-neural v1 --license-reviewed
NEURAL_DEVICE=cpu NEURAL_BATCH=4 bash scripts/train-media-neural.sh video_manipulation data/media-auth/video-neural v1 --license-reviewed
```
Actual dataset acquisition is not done by the training script.

## Evaluation and deployment gates
Report includes validation and test confusion counts, abstentions, accuracy, precision, recall, specificity, F1, AUC, coverage, and learning history. Scores are not calibrated probabilities. Existing numerical gate requires at least 50 examples per class per holdout and 70% recall/specificity including abstentions. Passing it is not evidence of real-world reliability. Use a separate unseen generator/codec/identity/speaker benchmark and document subgroup performance before deployment. Do not tune against test. Current candidates are native training artifacts only; safe inference export, runtime parity/latency/memory evaluation and reviewed neural registry integration are deliberately pending. Do not copy safetensors into the active JSON registry or imply the dashboard is using them.

## Offline candidate smoke check
After training, use the exact local candidate and a permitted research file (not a sensitive personal file). This checks the neural weights hash, tensor format and inference path, not generalization. Failed-gate models remain research-only.
```bash
.venv-media/bin/python media-neural/inspect_candidate.py \
  --candidate models/media-neural/image_generated-v2 --file path/to/reviewed-test-image.png
```
