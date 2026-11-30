# Phases 16–21 release acceptance record

Baseline: pre-cloud rehearsal commit 6813a1b, PR #2. This record distinguishes tested functionality from release acceptance. Do not deploy merely because a checklist exists.

| Phase | Evidence | Remaining acceptance |
| --- | --- | --- |
| 16 | Chromium automated login, consent, assessment, logout; five unit tests | Operator toolbar capture in Chrome and Edge, negative cases |
| 17 | Local isolation and owner authorization checks; isolated PostgreSQL restore | Review all high/critical scanner findings, remediate fixed versions and rerun gate; retention and audit review |
| 18 | 10M synthetic migrated scan rows, 10k owners; indexed history query 0.062 ms; ten-job p95 acceptance 603 ms and observed completion 3.01 s (earlier run) | Concurrent API workload, errors, saturation and bottleneck report |
| 19 | Six app CI jobs, mobile bundles, nine-service offline staging, inference-only kind, Terraform mock plans | Security gate green; no claim of full-stack Kubernetes |
| 20 | Private staging design and mocked plans | Real subscription quota/credits, reviewed cost, private management path, explicit approval, actual deployment, monitoring and rollback rehearsal |
| 21 | Architecture, requirements, HLD, LLD, database, API and testing documents | Record final accepted revision, release evidence, deployment and limitations |

## Reproduce on a disposable local environment

```sh
bash scripts/init-local.sh
docker compose up --build -d --wait --wait-timeout 300
bash scripts/verify-release.sh
```

For extension checks see [Phase 16](phase-16.md). For deployment and offline staging see [pre-cloud rehearsal](pre-cloud.md). Never run destructive volume cleanup against a real user database.

## Security decision

Review the private image reports from [release workflow](https://github.com/yaswanth0702/TrustShield-AI/actions/runs/46359077058). Prioritize findings with an available fix; rebuild, run functional tests, rescan, and compare image-specific reports. Record advisory, package, installed/fixed version, applicability, reviewer and expiry for any proposed exception. Do not suppress findings globally or disable the gate.

## Interview notes

The backend is a Java modular application; Python detection workloads are isolated. PostgreSQL is authoritative; Kafka and the outbox support asynchronous processing, Redis handles transient state, and Neo4j is a derived relationship graph. Discuss idempotency, owner isolation, retry/lease failure modes and bounded graph algorithms. The 10M-row benchmark is a synthetic database measurement, not a production throughput claim. Discuss tradeoffs of Compose versus Kubernetes and the private network boundary.

## Limitations

Learned multimedia models and native simulator acceptance remain deferred. A low risk score does not establish safety. No public release, production security certification or Azure deployment has been verified. This is a pre-release record, not a sign-off.
