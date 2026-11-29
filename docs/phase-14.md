# Phase 14A: local multimedia inspection

This is a partial milestone, not a validated deepfake detector. New Media inspection dashboard and authenticated POST /api/media/inspect accept raw binary PDF, PNG, JPEG, WAV, MP3 or MP4, up to 8 MiB. File name, extension and browser MIME are not used for format selection; magic bytes and parser validation determine support. PDF uses Poppler (rather than PyMuPDF) for bounded extraction from up to five pages, maximum 100 pages. If extraction yields no text, render and OCR the first page only. Image text uses Tesseract English; OpenCV decodes at most one QR per sampled image. Six fixed warning-language rules and limited QR lexical checks emit generic evidence, never the extracted text or QR payload. No URL is fetched. FFprobe checks stream count, declared duration (maximum 120 seconds), dimensions and audio limits; FFmpeg decodes up to five seconds of first audio stream to mono 16 kHz PCM and computes normalized RMS and clipped sample fraction, or samples the first video frame for OCR/QR. These measurements are not authenticity indicators. Image decode cap 12 megapixels, single frame only. Not a malware scanner; embedded attachments, digital signatures and media provenance are not verified.

## Isolation and privacy
Ninth service uses dedicated internal Docker network, no host ports, non-root user, read-only filesystem, 64 MiB tmpfs, 768 MiB memory, 1.5 CPU, 64 process limit, dropped capabilities and no-new-privileges. No database access or credentials are given to media. Parser subprocess is isolated in a process group; 25 second overall parser deadline, bounded native command output, per-process CPU and output-file limits; timeout kills group. One active parser; Spring gateway allows two in-flight uploads and local rate limits 20 per account/60 global per minute. Nginx gives only this endpoint an 8 MiB body limit. No raw file or report is intentionally persisted; RAM/tmpfs is temporary, not a guarantee of forensic erasure. User must confirm permission and avoid sensitive content. API is bearer-authenticated. Raw uploads are not put on Kafka or written to PostgreSQL. Normal text/URL scans continue when media is down. No DB migration or new secret. Parser isolation is defense in depth, not a complete production sandbox. Dependencies need review, lockfiles/digests and security audit before public use.

## Not delivered yet
Deepfake classification, image manipulation detection, synthetic voice classification, multimedia authenticity model training/evaluation, reliable confidence calibration, multi-frame temporal inference, and encrypted durable Kafka multimedia jobs. No models or datasets were downloaded. A future classifier must use licensed datasets and model weights, identity/source-disjoint evaluation and documented abstention thresholds; until then the API only permits authenticity=NOT_ASSESSED. No claim of deepfake accuracy. Do not infer authenticity from audio RMS, QR results, or OCR. This phase is not closed until the missing scope is implemented and validated. The inspection service is synchronous and reports are ephemeral by design; no media history or graph integration.

## Verification
From repo root:

```bash
cd ~/TrustShield-AI
git pull --ff-only && docker compose config --quiet && docker compose up --build -d --wait --wait-timeout 300
python3 scripts/phase14-test.py --outage
python3 scripts/smoke.py && python3 scripts/phase11-test.py && python3 scripts/phase13-test.py
```
Then run npm run typecheck and npm test in frontend. The fixture script creates synthetic PDF, JPEG, QR PNG, WAV, MP3 and MP4 and checks authentication, limits, no raw text/QR disclosure, no history persistence and outage recovery. No models required. Standalone parser tests in author environment passed 8 cases (PDF, PNG OCR, QR, WAV, MP3, MP4, malformed files and oversized file); committed parser blob matched the tested local file. Full Compose/Spring/HTTP/Playwright integration remains pending. No paid resource provisioned.

## Local verification
Developer terminal output confirms nine healthy services, media upload, PDF/OCR/QR/audio/video inspection, outage recovery, smoke/Phase 11/Phase 13 regression tests, TypeScript and one Playwright end-to-end test (8.7 seconds total). Phase 14A local gate passed.
