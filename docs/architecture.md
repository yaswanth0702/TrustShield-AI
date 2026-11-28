# TrustShield AI | Architecture baseline (Phase 2)
Status: design baseline, not production certification. 27 November 2026.

## Purpose
Help people recognize suspicious digital communications before disclosing information or transferring money. Start with student/job-seeker use cases, then general consumer protection and enterprise integrations. The product provides evidence and verification steps, not definitive accusations, identity authentication or automatic blocking.

## Current implementation
The private repository contains a dependency-free browser UI behind Nginx, Java Spring Boot synchronous scan API, Python FastAPI rules and optional SMS classifier, and PostgreSQL scan metadata. Docker Compose publishes only 127.0.0.1:8080. TEXT/URL use heuristic-v1; SMS requires a locally trained JSON artifact and returns 503 if unavailable. No raw input is persisted by the current scan table. Current preview is unauthenticated and must not be publicly deployed. No real dataset training or full-stack build has been verified in this phase.

## Target architecture
React/Next.js web, React Native mobile, opt-in browser extension; edge gateway; identity and scan API; asynchronous orchestration; Python modality-specific detectors; risk and evidence aggregation; consent-aware notifications; licensed threat intelligence ingestion; PostgreSQL, Redis/Valkey, Kafka, object storage and selectively pgvector/Neo4j/OpenSearch; model registry; Azure staging after budget and security gates.

See [HLD](hld.md), [LLD](lld.md), [database](database-design.md) and [target OpenAPI](api-v1.yaml). Design contracts are proposed, not claims of implementation. Existing unversioned routes remain separate from the target /api/v1 routes.

## Non-negotiables
- Explicit consent, least privilege, no background surveillance; no sharing of private scan contents.
- No fetch of suspicious URLs in the preview; later use isolated egress if justified.
- Treat raw content, model output and user reports as untrusted. Never declare a low score safe.
- Separate heuristics, spam classification and calibrated fraud probabilities; disclose missing evidence.
- License/provenance checks before data/model use; synthetic data for engineering load tests only.
- $0 out-of-pocket target; no automatic paid upgrade or public deployment.
- Keep project private; measure before claiming throughput, availability, coverage or accuracy.

## Phase 2 completion criteria
Requirements with priorities; target HLD and diagrams; class/state/sequence design; relational model and constraints; versioned API contract; DSA traceability; threat model, edge-case matrix and testing plan; explicit decision log and phased release gates. Architecture will evolve through reviewed ADRs as implementation reveals constraints.

## Phase 5 implementation update
The existing synchronous preview now uses Spring Security and owner-scoped app_v1 storage; anonymous public schema records are preserved but not served. See [Phase 5](phase-5.md). Target async API remains future work.
