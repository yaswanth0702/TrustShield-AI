# Phase 4 | Database engineering
## Migration approach
Flyway owns public schema migration history. Local-only baseline-on-migrate at version 0 adopts the pre-Flyway schema; V1 creates or validates the existing preview table, V2 backfills ordered evidence and adds optional idempotency, V3 creates a separate owner-ready app_v1 schema. Do not use automatic baselining in production; review existing schema and baseline explicitly. Existing anonymous scan UUIDs and evidence remain intact. Legacy evidence JSON is retained for migration verification; repository writes both representations in one transaction, reads normalized evidence. Do not downgrade to the old writer after migration. Future migration may remove the redundant column after verification. The migration fails on invalid legacy evidence; do not manually clear migration history.

## Run upgrade on existing Mac volume
Keep Docker Desktop running. From project root:
```bash
git pull --ff-only
bash scripts/init-local.sh
bash scripts/backup-db.sh
docker compose up --build -d --wait --wait-timeout 180
python3 scripts/smoke.py --restart
python3 scripts/phase4-test.py
```
Backup creates a local protected custom-format dump, checks the archive list; no full restore drill yet. Never run down -v on this volume. If upgrade fails, inspect backend logs and preserve backup; do not force a rollback or delete the volume. For fresh installs skip backup (no old database). The initialization script adds a separate HMAC key without replacing the DB password. Keep .env and backups private. Rotating the HMAC key invalidates old replay fingerprints; plan migration before rotation.

## Current application behavior
POST /api/scans remains synchronous and local-only. Optional Idempotency-Key is 16-128 ASCII safe characters. Same exact type+content+key replays original result (201), different content returns 409, missing key creates new scan. Fingerprint is HMAC-SHA256, no raw submitted content persisted. A unique constraint handles concurrent races; competing requests may both call detector but only one result commits. Remote detection is outside the short DB transaction. Evidence is written atomically with scan; SQL readback preserves order. Current preview keys are globally scoped to the local instance, not production tenant authorization.
Hikari pool: max 10, minimum idle 2, acquisition timeout 3 seconds. Database connectivity errors return 503. No latency claim without measurement.

## Owner-ready schema
app_v1.users, sessions, scans, scan_inputs, detector_attempts, assessments, evidence, outbox_events and processed_events. Foreign keys, scoped idempotency, state/score constraints, partial indexes for history and recovery, unique attempt and assessment keys. ScanStateRepository contains owner-scoped optimistic compare-and-set transition logic. Authentication, job claim/lease fencing, transactional outbox publishing, tenant authorization and actual v1 endpoints are later phases. The v1 schema is foundation, not a functioning multi-user app. Consent, reports, graph, notifications and model registry tables will arrive in their own phases.

## Verification gates
- Successful fresh migration and upgrade with existing legacy data.
- Existing scan readback and evidence backfill unchanged.
- Eight concurrent same-key API calls yield one ID; mismatch 409; bad key 400.
- SQL tests exercise uniqueness, foreign keys, check constraints, CAS and subtransaction rollback; fixtures rolled back.
- Java unit tests for fingerprint and state transitions.
- Repeat local smoke after migration. CI configured to execute database tests; actual run results must be observed.
No performance, coverage or production security claims yet.

CI has separate clean-install and legacy-upgrade jobs. The legacy job seeds a known Phase 3 record and verifies its original ID, score, method and evidence order through the API after migration. Automatic baselining is enabled only by the local Compose configuration, disabled by default in application properties.

## Verification and subsequent changes
Developer terminal screenshot confirms local Docker build, smoke/restart, concurrent idempotency and SQL checks passed twice. Phase 5 supersedes anonymous API behavior; legacy rows are preserved but no longer served. Follow [Phase 5](phase-5.md) for current instructions.
