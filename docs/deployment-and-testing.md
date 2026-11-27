# Deployment and validation plan

## Local development
Docker Compose on ARM64 and AMD64; pinned compatible images, build stages, non-root where possible, health/readiness checks, internal networks, named DB volumes, .env ignored. Current command in local-run.md. Phase 3 verifies clean startup, service health, scan submission, readback, restart/persistence, invalid input and shutdown. Never use docker compose down -v on data you need. Current preview has no auth and must stay loopback only.

## CI/CD
PR: format/lint, Java Maven tests, Python pytest, frontend checks, API schema validation, Testcontainers or Compose smoke, dependency/secret and container scans. Main: versioned immutable artifacts, SBOM, multi-arch build after runner verification. Staging deploy only after explicit cost/security approval; production manual gate with rollback and backward-compatible schema. No cloud credentials in Git; prefer workload identity / OIDC with scoped roles. Never claim CI green unless actual run observed.

## Testing matrix
| Layer | Tool / method | Gates |
|---|---|---|
| DSA and Java domain | JUnit, property and concurrency tests | boundaries, complexity benchmarks, state invariants |
| Python detector/trainer | pytest | malformed inputs, Unicode, no artifact, dedup, reproducibility |
| PostgreSQL | Testcontainers | migrations, uniqueness, owner access, rollback, race |
| Kafka/Redis | Compose/Testcontainers | duplicate delivery, restart, lease recovery, quota concurrency |
| API contract | OpenAPI validation and integration tests | statuses, enums, error shape, auth |
| Web/mobile | Playwright / platform tests | accessibility, error states, history, delete |
| Security | scoped OWASP ZAP, dependency/image scans | no unauthorized data access or critical/high unresolved issue |
| ML | separate held-out real datasets | precision, recall, PR-AUC, coverage, calibration, modality subgroup performance |
| Load | k6 plus synthetic generator | throughput, p95/p99, queue depth, memory, CPU, error rate |
| Recovery | backup/restore and fault injection | documented measured RPO/RTO; no accepted job lost silently |

## Benchmark plan
Seed 10M synthetic metadata rows in batches, reproducible seed, no real personal data. Record hardware, architecture, memory, DB size, index sizes, dataset seed, commit, versions. Warm-up then step load 10/50/100/250/500 accepted requests/sec as resources allow; separate burst and steady scenarios, 10k simulated sessions only if feasible. Record accepted vs completed, errors, 429/503, p50/p95/p99, queue age, worker utilization, database query latency. Test 10M row pagination independently of concurrency. Do not extrapolate local results to production or claim target achieved unless observed. Keep tests within user's laptop/cloud resource budget.

## Observability
Correlation IDs (no raw payload), structured redacted logs, OpenTelemetry traces, Prometheus metrics and Grafana. Alert on queue age, 5xx, DB pool saturation, failed jobs, model unavailable, stale feeds, disk and credit usage. SLI acceptance availability = successful valid requests / eligible requests (document exclusions); completion SLI measured separately. Limit cardinality: no user IDs in metric labels.

## Azure and zero-cost constraint
Student credits previously confirmed by user screenshot; remaining balance must be checked at deploy time. Prefer one small approved staging runtime with Docker, not multiple always-on managed services. AKS/Kafka/GPU/managed databases only after cost analysis and explicit approval; local Kubernetes (kind/minikube) for orchestration practice. Set budget alerts, resource tags, allowed regions/SKUs, teardown and expiry review. Alerts alone are not spending caps. No provisioned resources in Phase 2. Public exposure requires TLS, identity, retention, security and testing gates.
