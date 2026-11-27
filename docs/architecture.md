# Architecture and delivery plan
## Product
TrustShield screens user-submitted suspicious text, URLs, documents, audio and video. Never label a person a criminal or guarantee safety. Start with explicit, consent-based scans. No automatic browsing of suspect URLs, background message surveillance or sharing private content.
## Service boundaries
Web/mobile/extension -> HTTPS gateway -> Spring Boot scan API -> Python inference. PostgreSQL owns scan metadata. Redis caches public threat evidence; Kafka carries scan events using an outbox and idempotent consumers. Object storage holds consented media with retention limits. Workers isolate file parsing and network access. Model registry tracks evaluation, provenance and rollback. Use tenant-level authorization before enabling shared hosting.
## MVP contract
POST /api/scans {type: TEXT|URL, content: string} returns id, score, level, evidence, method, createdAt. GET /api/scans/{id} returns stored metadata. Initial local-only service binds to loopback; no authentication yet. Do not expose publicly. No raw input persistence. Scores are heuristic indicators, not probabilities. Later use authenticated asynchronous jobs, status and cancellation.
## Data and ML
UCI PhiUSIIL (URL), SMS Spam Collection, EMSCAD (jobs), licensed email corpora, ASVspoof and FaceForensics++ subject to terms. Track source, license, date, hash and split. Avoid duplicate/domain/source leakage; test on newer held-out data. Measure precision, recall, PR-AUC, calibration and abstention. Synthetic data only for system load testing. Threat feeds require separate terms and credentials.
## DSA and LLD
Use hash maps for evidence counts, trie or Aho-Corasick for phrase search, edit distance for lookalike analysis, bounded priority queues for scheduling with aging, graph BFS/DFS and union-find for investigation, Bloom filters with authoritative verification, LRU for bounded local caching. Strategy detector interface, factory/router, repository, state machine, adapter, circuit breaker. Implement only when justified; benchmark custom algorithms.
## Edge cases
Reject malformed, oversized and unsupported input; handle Unicode, duplicate requests, timeouts, dependency failure, conflicting predictions, stale intelligence, missing evidence, retries, worker crashes, cancellation, queue saturation, tenant isolation, SSRF, prompt injection, malicious media, poisoning and drift. Never dereference submitted URLs in MVP. Later network scanner must block private/loopback/link-local destinations, validate every redirect and enforce egress controls.
## Release gates
1. Local vertical slice: UI -> API -> detector -> database -> result; Docker and tests.
2. Auth, authorization, rate limiting, idempotency, data retention, observability.
3. Licensed dataset ingestion, trained text/URL/job models and independent validation.
4. Redis/Kafka workers, threat intelligence, fraud graph, document analysis.
5. Audio/video models, mobile and extension with explicit permissions.
6. Load and security testing, CI/CD, multi-arch containers, cloud staging.
7. Budget-controlled deployment; no paid services or public exposure without approval.
## Targets (unmeasured)
10M synthetic records; 10k concurrent simulated users; 500 accepted scans/sec; p95 acceptance <200ms for asynchronous API; 80%+ meaningful test coverage. Measure on documented hardware. Free infrastructure cannot be assumed to meet these targets.
