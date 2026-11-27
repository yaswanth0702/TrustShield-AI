# High-level design

## Current vs target
Current local path: Browser -> Nginx -> Spring Boot -> FastAPI -> PostgreSQL (Spring Boot persists metadata). The database and inference service are not published. Future clients use a gateway and versioned asynchronous APIs. Start with a modular Java backend and separate Python service; split further only on measured isolation or scaling needs.

## Target context
```mermaid
flowchart LR
  User[Consumer or student] --> Web[Web / mobile / extension]
  Web --> Edge[HTTPS gateway and limits]
  Edge --> API[Java application]
  API --> Identity[Identity module]
  API --> DB[(PostgreSQL)]
  API --> Upload[Quarantine storage]
  API --> Relay[Transactional outbox relay]
  Relay --> Kafka[(Kafka)]
  Kafka --> Work[Bounded modality workers]
  Work --> Models[Python inference]
  Work --> Cache[(Redis)]
  Work --> DB
  Work --> Risk[Risk aggregation]
  Risk --> DB
  DB --> Notify[Opt-in notification worker]
  Feeds[Licensed threat feeds] --> Ingest[Ingestion and review]
  Ingest --> DB
  Ingest --> Graph[(Optional graph / vector index)]
  Train[Offline training and evaluation] --> Registry[Versioned model registry]
  Registry --> Models
  API --> Obs[Metrics traces and redacted logs]
  Work --> Obs
```

## Boundaries and ownership
| Module | Owns | Interface / failure policy |
|---|---|---|
| Gateway | request limits, TLS, routing | HTTP; reject oversized requests; backpressure |
| Identity | users, sessions, consent | signed short-lived token, revocable refresh; fail closed |
| Scan API | jobs, idempotency, history, deletion | PostgreSQL transaction; no public input in logs |
| Outbox relay | delivery from committed events | at-least-once; idempotent publication and consumption |
| Detector workers | detector attempts and evidence | bounded queue, timeout, versioned result; partial/unavailable |
| Risk engine | assessment rules, explanations | deterministic aggregation; no unsupported probability |
| Threat ingest | source, provenance, expiry | pull licensed feeds; stale status exposed |
| Graph/search | derived read model | rebuildable from authoritative moderated data |
| Notifications | opt-in delivery | terminal assessment only; deduplication |
| Training/registry | datasets, metrics, artifacts | offline; pinned model and rollback |

## Asynchronous sequence (target)
```mermaid
sequenceDiagram
 participant U as Client
 participant A as Scan API
 participant P as PostgreSQL
 participant R as Outbox relay
 participant K as Kafka
 participant W as Worker
 participant D as Detector
 U->>A: POST /api/v1/scans + idempotency key
 A->>A: Authenticate, validate, reserve quota
 A->>P: Atomic job + encrypted short-lived payload ref + outbox
 P-->>A: Commit
 A-->>U: 202 + scan ID
 R->>P: Read unsent events
 R->>K: Publish IDs, not raw content
 K->>W: Task (at least once)
 W->>P: Claim with lease and attempt token
 W->>D: Authorized bounded input
 D-->>W: Versioned evidence
 W->>P: Atomic conditional result + state + outbox
 U->>A: GET /api/v1/scans/id
 A->>P: Owner-scoped read
 A-->>U: Status and permitted evidence
```

Payload handling: authenticated scan submission temporarily stores encrypted input with expiry; raw input is not copied to Kafka, logs, caches or durable result records. Object keys are random, access is scoped, cancellation/deletion revokes subsequent access. Use short-lived reference cleanup and reconciliation for orphaned uploads. Media starts quarantined; verification and malware screening precede extraction.

## Scale and capacity assumptions
100k/day is about 1.16 requests/sec average; 500/sec is a separately tested burst, not sustained capacity. Example five-second burst creates up to 2,500 accepted jobs before worker drain. Actual queue growth depends on service rate and quota. Bound per-user queued jobs and system backlog; return 429 or 503 rather than accepting unbounded work. Worker capacity is measured per modality, not inferred from users. At 10M rows, 1 KiB average metadata is roughly 10 GB before indexes and overhead; measure real row size, backups and storage. Media is a separate capacity budget. Free-tier deployment uses reduced limits, not the load-test targets.

## Consistency, scaling and failure
PostgreSQL is authoritative for ownership, job state and results. Transactional outbox avoids dual-write gaps; exactly-once business effect is enforced by unique keys and conditional transitions, not assumed from Kafka. Partition events by scan ID for ordering per scan; use event schema version and attempt token. Redis cache is optional; private payload not shared across tenants; public threat evidence keyed by normalized entity + feed/model version + expiry. On Redis quota failure, enforce conservative local limits or reject sensitive operations; no bypass. Read replicas/partitioning only when measured. Search/graph are eventually consistent, source and timestamp shown. Use a bounded scheduler with aging and separate CPU/GPU pools; no untrusted user priority.

## Deployment view
```mermaid
flowchart TB
  B[Browser] --> N[Gateway / ingress]
  subgraph Local Docker Compose
    N --> A[Java]
    A --> I[Python]
    A --> P[(PostgreSQL volume)]
    A -. later .-> R[(Redis)]
    A -. later .-> K[(Kafka)]
    K -. later .-> W[Workers]
  end
  subgraph Later Azure staging
    C[Container runtime + HTTPS]
    S[Private persistent storage]
    M[Monitoring and cost alerts]
    C --> S
    C --> M
  end
```
Only loopback local gateway is exposed. Cloud runtime selection follows cost, security and measured capacity. No public deployment until release gates pass. Kubernetes manifests and Terraform are later artifacts, not prerequisites for a local prototype.
