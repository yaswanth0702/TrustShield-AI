# Phase 14 completion workflow

Phase 14A inspection and encrypted media jobs passed the operator's local integration/outage tests. Image and voice historical training gates passed. The last terminal screenshot confirms 3 image and 4 voice infrastructure tests passed, but both registries are empty. No independent benchmark has been evaluated and no neural model is active. Face/video real training remains outstanding.

## Software
All four neural paths now have opt-in ONNX export, registry management, activation and rollback. Face inference accepts 128x128 crops only; it does not detect or verify that a face exists. Video inference samples six whole frames, not face tracking or lip sync, and is limited to reviewed 1–10 s MP4 clips. Input limits and existing parser isolation remain in effect. No broad authenticity verdict.

```bash
cd ~/TrustShield-AI
git pull --ff-only
.venv-media/bin/python -m pip install 'onnx>=1.17,<2' 'onnxruntime>=1.20,<2'
.venv-media/bin/python media-neural/test_onnx_parity.py
docker compose up --build -d --wait --wait-timeout 300
docker compose exec -T media python /app/test_neural_visual.py
python3 scripts/phase14-status.py
```
The parity test is a fixture test of all four architectures, not benchmark accuracy.

## Acquire independent data locally
- GenImage: https://github.com/GenImage-Dataset/GenImage (download ONE unseen generator, e.g. BigGAN; official val/ai and val/nature). Terms: https://github.com/GenImage-Dataset/GenImage/blob/main/License ; noncommercial research only, CC BY-NC-SA 4.0 with additional terms. Review before download and derived-model use. Not automatically independent: review source overlap with CIFAKE and generator/version.
- In-the-Wild: https://huggingface.co/datasets/mueller91/In-The-Wild (dataset card CC BY-SA 4.0; review original audio rights and terms). https://deepfake-demo.aisec.fraunhofer.de/in_the_wild . Review speaker and source overlap with ASVspoof; new public-figure sources are not a proof of identity independence. Official ZIP can be downloaded using curl with resume from the dataset card URL. Extract locally only after review.
- FaceForensics++: https://github.com/ondyari/FaceForensics/blob/master/dataset/README.md ; request access and accept terms. Use approved source/target identity-isolated splits and reviewed face crops and short video clips. A separate licensed benchmark (e.g. approved Celeb-DF) is needed for external evaluation.

## Prepare independent subsets
The new adapter creates fresh versioned manifest directories from reviewed local files, normalizes inputs, checks group overlap, and records excluded samples. Defaults 100 examples per class, 200 external examples per task. No labels invented. GenImage val/ai and val/nature are official label folders; path groups are not verified source identity groups. For In-the-Wild the adapter expects official file,speaker,label metadata with bona-fide/bonafide or spoof labels. If the archive layout differs, use a reviewed inventory CSV instead. Requires native FFmpeg for audio/video (brew install ffmpeg if absent).

```bash
.venv-media/bin/python media-neural/prepare_reviewed.py --task image_generated \
  --mode external --layout genimage --root data/media-auth/GenImage/BigGAN \
  --output data/media-auth/independent-image --dataset 'GenImage BigGAN official val' \
  --license 'REPLACE with reviewed terms' --license-reviewed
.venv-media/bin/python media-neural/prepare_reviewed.py --task synthetic_voice \
  --mode external --layout wild --root data/media-auth/in-the-wild \
  --inventory data/media-auth/in-the-wild/meta.csv \
  --output data/media-auth/independent-voice --dataset 'In-the-Wild official release' \
  --license 'REPLACE with reviewed terms' --license-reviewed
```
Adjust the source root to actual extracted directories. Then execute existing export_image.py and export_voice.py commands in phase-14b-final.md. Do not change thresholds after looking at independent results. No activation unless gates and permissions pass.

## Face and video train and evaluate
Use reviewed inventory CSV path,label,group,split; group must link source and target identities, and splits must be identity/source-disjoint. Prepare face crops offline using a consistent detector, preserving source groups. For video, prepare 1–10 second clips with reviewed labels and source groups. For each task use --layout inventory --mode train with 100 per class per split (600 samples) and --mode external with test-only reviewed separate dataset. Example face training:
```bash
.venv-media/bin/python media-neural/prepare_reviewed.py --task face_manipulation \
  --mode train --root data/media-auth/approved-face-source \
  --inventory data/media-auth/approved-face-source/reviewed.csv \
  --output data/media-auth/face-neural --dataset 'REPLACE with reviewed version' \
  --license 'REPLACE with reviewed terms' --license-reviewed
export MEDIA_DATASET_NAME='REPLACE with reviewed version'
export MEDIA_DATASET_LICENSE='REPLACE with reviewed terms'
NEURAL_BATCH=8 bash scripts/train-media-neural.sh face_manipulation data/media-auth/face-neural v1 --license-reviewed
```
For video replace task with video_manipulation, source/output with corresponding video directories and use NEURAL_BATCH=4 NEURAL_DEVICE=cpu. Candidate folders follow models/media-neural/TASK-v1. External preparation uses --mode external and test-only manifests. Then export:
```bash
.venv-media/bin/python media-neural/export_visual.py \
  --candidate models/media-neural/face_manipulation-v1 \
  --original-root data/media-auth/face-neural \
  --original-manifest data/media-auth/face-neural/manifest.csv \
  --external-root data/media-auth/independent-face \
  --external-manifest data/media-auth/independent-face/manifest.csv \
  --external-dataset 'REPLACE with reviewed version' \
  --external-license 'REPLACE with reviewed terms' \
  --registry models/media-auth/neural-face --reviewed-independent-research
```
Repeat with video_manipulation, video-neural, independent-video, neural-video. If gate fails, retain inactive. For passing bundles use manage-neural-model.py face/video activate --version EXACT_VERSION --reviewed-local-research. Set MEDIA_NEURAL_FACE_ENABLED=1 or MEDIA_NEURAL_VIDEO_ENABLED=1 only for approved local research, rebuild media, then run phase14b-active-test.py --face PATH --video PATH on reviewed supported files. Check active version, CPU latency and memory under parser limits. Disable if errors. Existing image/voice flags still work. No public deployment or arbitrary photo inference claims.

## Closure criteria
Phase 14 is not fully validated until all four actual trained candidates pass independent research gates, reviewed export and enabled API smoke tests, and latency/memory and data terms are verified. Any failed or unlicensed detector must remain inactive and explicitly identified as incomplete. No extra paid resources or datasets are provisioned by this commit.
