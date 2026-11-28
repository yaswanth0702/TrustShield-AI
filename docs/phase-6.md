# Phase 6: Java services and resilience
## Scope and design
Keep the Java backend as one modular deployable with independent Python inference; no artificial distributed service split or new cloud cost. The existing /api/scans synchronous routes and response schema remain unchanged. The target async /api/v1 design is separate and not implemented here.
- ScanController handles HTTP and authenticated owner extraction; ScanService orchestrates idempotency, routing, risk validation and persistence; ScanStore is the repository port and ScanRepository is the PostgreSQL adapter.
- DetectorStrategy + DetectorRegistry provide type-based strategy/factory selection via an immutable hash map. TEXT, URL and SMS strategies share PythonDetectorClient, the REST adapter. RiskAssessmentService validates detector score, labels, method and evidence; it does not fabricate predictions or combine unrelated scores.
- Remote inference remains outside DB transactions. Existing owner-scoped uniqueness, atomic result writes, history and deletion remain.
## Resilience
Each type has a local circuit: three consecutive failed logical requests open it for 15 seconds; one half-open probe is allowed. A generation counter fences stale outcomes from prior circuit epochs. Only transport/protocol failures count toward the circuit; semantic evidence validation is separate. All types share 16 immediate-admission slots; full pool returns 503. At most one retry on I/O error or 502/503/504; 100 ms delay, connect timeout 1 s, read timeout 3 s per attempt. No retries on invalid input or missing optional SMS artifact; SMS 503 is currently interpreted as unavailable model. Inference is side-effect-free. No DB transaction during retry. Circuit and limits are per process, not distributed. Gateway timeout 25 s is not a strict total deadline; asynchronous queue/deadline support is later.
## Errors and observability
HTTP validation, domain, dependency, authentication and authorization errors return redacted application/problem+json with stable code and correlation ID. Gateway and unexpected framework errors may differ. Server-generated correlation UUID is returned in X-Correlation-ID; structured SLF4J key-value logs record matched route template, method, status and duration, not raw request path/body or credentials. Micrometer counters track detector outcomes and retries by bounded type/code. Prometheus export/tracing later; no raw user data in metric labels.
## API contract
Current OpenAPI 3.0.3 contract is served at http://localhost:8080/api/docs/openapi.yaml (JSON representation valid as YAML). Import into Swagger Editor or a local OpenAPI client. No bundled Swagger UI or additional dependencies in this phase; no upload of secrets to third-party tools. The earlier docs/api-v1.yaml is target async design only.
## Verification
Unit tests: circuit transitions/late results, replay bypasses detector, invalid output not persisted, owner routing, retry on transient response and no retry on validation. Regression scripts from phases 3-5 remain. New phase6-test.py verifies correlation/problem contract, OpenAPI paths, and optionally stops inference, verifies failures/circuit open, restarts it and checks recovery. Outage test briefly interrupts local scanning; never use on shared/production service. No migration or schema change in this phase.
```bash
git pull --ff-only
docker compose up --build -d --wait --wait-timeout 180
python3 scripts/smoke.py --restart
python3 scripts/phase4-test.py
python3 scripts/phase5-test.py
python3 scripts/phase6-test.py --outage
```
No public deployment, paid resources or unverified performance claims. Full Java build, CI and local runtime checks pending.

## Verification record
Developer screenshot confirms local Java build, four healthy containers, smoke/restart, database and identity regressions, problem details, OpenAPI, inference outage, circuit opening and recovery. Local Phase 6 gate passed; independent CI verification pending.
