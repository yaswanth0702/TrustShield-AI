# Architecture decisions and phase gates

| ADR | Decision | Reason / tradeoff |
|---|---|---|
| 001 | Java modular backend plus Python inference | isolate ML dependencies; avoid premature microservice sprawl |
| 002 | PostgreSQL authoritative | transactional jobs, idempotency, owner checks; derived stores eventually consistent |
| 003 | Kafka + transactional outbox later | durable async work; added ops and retry complexity |
| 004 | Redis optional | cache/limits; source of truth remains DB |
| 005 | Docker Compose first, Kubernetes later | reproducible local ARM64/AMD64, lower cost |
| 006 | Explicit scan and short-lived raw input | privacy; async processing needs bounded temporary storage |
| 007 | Model and rule scores separate | spam is not fraud probability; abstention and evidence required |
| 008 | Public URL analysis without network in preview | minimizes SSRF and exposure; future isolated scanner only if justified |
| 009 | Graph/vector/search after data quality | avoid storing unverified links and unnecessary systems |
| 010 | Azure local-first, no paid upgrades | student credits finite; staging scale reduced |
| 011 | v1 async API separate from preview | backward compatibility; no false claim current service supports target |
| 012 | OIDC or carefully implemented first-party identity | choose after Phase 5 review; avoid inventing auth protocol |

## Phases and exit gates
1. Setup: private repo, Docker installed, student credit screenshot (done as previously reported).
2. Architecture: requirements, HLD/LLD, schema, API, threats, tests, decisions committed (design baseline).
3. Project/Docker: verify clean build, health, local scan/readback, persistence, multi-arch feasibility.
4. Database: migrations, constraints, integration tests, owner-ready schema.
5. Identity: authenticated users, owner authorization, session revoke, negative tests.
6. Java services: modular controller/service/repository, contracts and error mapping.
7. DSA: integrate algorithms with benchmarks and negative tests; not just unused utility code.
8. Data: source/license manifest, safe ingestion, validation and dedup.
9. ML: real licensed data, reproducible training, held-out metrics, abstention and model card.
10. Kafka/Redis: durable outbox, leases, retry, dead letters, quotas and cache.
11. Risk: evidence aggregation, partial/inconclusive, provenance and method.
12. Web: accessible React/Next.js, history/deletion and error states.
13. Graph: reviewed entity links, bounded traversal and optional semantic retrieval.
14. Media: scoped local inspection and durable encrypted media jobs closed based on operator-reported checks. Learned image/video/voice/face authenticity research deferred; no validated active media models. See [closeout](phase-14-closeout.md).
15. Mobile: user-initiated scan, permissions and test.
16. Extension: minimal permissions, no background collection without explicit design/consent.
17. Security: threat matrix, isolation, audit, retention and recovery.
18. Scale: synthetic 10M records, load and bottleneck report; targets not guarantees.
19. Orchestration/CI: verified builds, scanning, local K8s, Terraform plan.
20. Deployment: credit check, cost estimate, explicit approval, TLS/auth, monitored staging, rollback.
21. Documentation: final reproducibility, measured results, limitations, interview notes.

## Open questions / deferred decisions
Actual corpus licenses and model generalization; Azure quota and balance at deployment; expected hardware and test load; identity provider choice; exact retention requirements; mobile platform permission constraints; commercial compliance and independent security review. Resolve at corresponding phase, not by guessing. Architectural completion does not mean product completion or tested deployment.
