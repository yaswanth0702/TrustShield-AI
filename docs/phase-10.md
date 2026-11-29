# Phase 10: Redis, Kafka and asynchronous scan processing

The TrustShield AI name, original synchronous API and existing models are retained. Local Compose adds Redis, single-node Apache Kafka KRaft and an independently running Spring Boot worker using the existing detector interface. No public ports for Redis, Kafka or worker; no paid infrastructure. Single-node is not high availability.

## Flow
POST /api/jobs accepts the same four scan kinds as /api/scans, optional Idempotency-Key and priority (0 highest, 10 lowest, default 5). It returns HTTP 202 and job metadata. PostgreSQL transaction creates a QUEUED scan, encrypted input and outbox row. Kafka carries event UUID only. The worker publisher retries until the dispatch consumer records the event and marks the job ready in one transaction. Kafka offset commits after DB success. The worker claims ready jobs with SELECT FOR UPDATE SKIP LOCKED, two concurrent tasks per worker, and a 60s lease. Numeric priority plus two seconds per priority step yields aging; earlier low-priority work cannot be indefinitely overtaken by newly arriving high-priority work. This is database-backed priority scheduling, not the earlier in-memory heap. Inference outside DB transactions. Lease-token fencing prevents stale workers from committing. Result, evidence, completed status and ciphertext cleanup commit together. Read via GET /api/jobs/{id}, GET /api/jobs (20 recent), and GET /api/scans/{id} once completed. The UI supports background checkbox and status polling. A completed job remains as metadata if the associated assessment is deleted.

## Reliability and security
15-minute deadline, max 3 attempts, 5/10 second backoff for dependency failures, expired leases recover or terminate. Invalid input fails without retry. Terminal failures/expiration write a dead-letter outbox event; Kafka dead-letter topic contains event UUID, not raw payload. Delivery is at least once; durable dedup and fenced commits provide one persisted assessment, not exactly-once computation. Broker outage queues work in PostgreSQL; no broker durability beyond single node. Redis Lua quota uses server time and sorted sets: 20 new async requests per owner and 120 globally per rolling minute; replays bypass admission when already stored. Simultaneous replays can consume extra quota before DB dedup. Durable per-owner pending cap 20. Auth rate limits remain local; distributed quota applies to async submissions. Terminal job status cache is owner-scoped, 30s TTL, no raw content; DB fallback on cache failure. New async submissions fail closed when Redis unavailable; synchronous API unaffected. Cache/queue are not production HA. No automated key rotation. AES-256-GCM random nonce, AAD binds scan/owner/type; temporary ciphertext is cleared on terminal state, not guaranteed physical erasure from backups/WAL. Deadline cleanup needs worker running. Never submit sensitive data in preview. Keep ASYNC_INPUT_KEY with existing secrets, don't rotate while jobs pending; never commit .env. User-level job cancellation, production retention and distributed auth quotas deferred.

## Run locally
```bash
git pull --ff-only
bash scripts/init-local.sh
bash scripts/backup-db.sh
docker compose up --build -d --wait --wait-timeout 240
python3 scripts/phase10-test.py --outage
```
Use default email-disabled Compose; tests briefly stop Kafka, Redis and worker. Never run outage tests on shared/production systems. Run prior smoke, phase4, phase5, phase6, phase7, onboarding and phase9 tests. No volume deletion. CI runs the integration script with outages; CI/runtime not yet observed. New tests include encryption/tamper, concurrent submission, owner isolation, actual Kafka duplicate redelivery, DB result persistence, terminal cleanup, DLQ delivery, dependency isolation and worker restart. Forced mid-flight lease expiry, full queue stress and multi-worker load benchmarks still need testing. No throughput or latency claims. Single-broker image is Apache Kafka 3.9.1; version choice for local compatibility only, review security updates before production. 

Optional measured local benchmark: `python3 scripts/benchmark_async.py --count 10`. Reports observed p50/p95/max acceptance and completion timings; polling delay included. No production capacity claim. The distributed quota and priority implementation are not yet stress-tested at full load.

## Startup hotfix
Corrected a malformed shell expression in init-local.sh and added authenticated /api/jobs routes to SecurityConfig (owner scoping remains in repository/controller). Run `bash scripts/test-init-local.sh` to check upgrade and repeated initialization without altering real credentials. Then run `bash scripts/init-local.sh` before Compose commands. Full runtime verification remains pending.

## Local verification record
Developer screenshots confirm seven healthy services, async acceptance, owner isolation, deduplication, outbox, Kafka redelivery, persistence and ciphertext cleanup; terminal failure and DLQ; Kafka, Redis and worker recovery; all chained regressions passed. Ten-job synthetic local benchmark: acceptance p50 21.32 ms, p95/max 45.044 ms; observed completion p50 1551.624 ms, p95/max 2664.022 ms; elapsed 2.727 seconds including polling. Not a production capacity measurement. Core Phase 10 gate passed.
