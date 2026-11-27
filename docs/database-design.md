# Database design

## Phase 4 implementation
See [migration guide](phase-4.md) for actual tables and upgrade tests. Flyway migrations V1-V3 preserve public.scans, add normalized evidence and local idempotency, and prepare app_v1 core tables. The remaining target entities below are planned.

## Legacy schema before Phase 4
The preview uses scans(id UUID PK, kind, score 0..100, level, evidence TEXT JSON representation, method, created_at) plus created_at index. It has no owner or asynchronous state; it is local only. Existing schema.sql remains unchanged in Phase 2.

## Target relational model (proposed)
```mermaid
erDiagram
 USERS ||--o{ SESSIONS : has
 USERS ||--o{ SCANS : owns
 SCANS ||--o{ SCAN_INPUTS : references
 SCANS ||--o{ DETECTOR_ATTEMPTS : runs
 SCANS ||--o{ ASSESSMENTS : produces
 ASSESSMENTS ||--o{ EVIDENCE : contains
 SCANS ||--o{ OUTBOX_EVENTS : emits
 SCANS ||--o{ FEEDBACK : receives
 USERS ||--o{ REPORTS : submits
 REPORTS ||--o{ THREAT_OBSERVATIONS : supports
 THREAT_ENTITIES ||--o{ THREAT_OBSERVATIONS : observed
 THREAT_ENTITIES ||--o{ THREAT_LINKS : connects
 USERS ||--o{ NOTIFICATIONS : receives
```
| Table | Key and important columns |
|---|---|
| users | UUID PK, normalized email unique, password hash or IdP subject, role, status, created_at |
| sessions | UUID PK, user FK, refresh token hash, expires_at, revoked_at |
| scans | UUID PK, owner FK, type, state, version, idempotency_key, request_hmac, deadline_at, created_at, updated_at, deleted_at |
| scan_inputs | UUID PK, scan FK, random object key, content type, byte size, consent ref, expires_at, deleted_at |
| detector_attempts | UUID PK, scan FK, detector/version, attempt number, lease token/expiry, status, error code |
| assessments | UUID PK, scan FK, policy_version, status, nullable score, score_kind, level, created_at |
| evidence | UUID PK, assessment FK, code, severity, source, source_version, observed_at, redacted detail |
| outbox_events | UUID PK, aggregate_id, event_type, schema_version, payload IDs, created_at, published_at, attempts |
| processed_events | consumer_id + event_id composite PK, processed_at |
| feedback | UUID PK, scan FK, owner FK, feedback type, moderated status, created_at |
| reports | UUID PK, submitter FK, consent, status, created_at |
| threat_entities | UUID PK, entity_type, normalized public identifier, uniqueness by type and identifier |
| threat_observations | UUID PK, entity FK, report or licensed source FK, status, confidence, observed_at, expires_at |
| threat_links | UUID PK, from/to entity FK, evidence ref, relationship type, observed_at, expires_at |
| notifications | UUID PK, recipient FK, scan FK, channel, event id, delivery status |
| audit_events | UUID PK, actor/subject IDs, action, outcome, correlation ID, timestamp; redacted |
| model_versions | model/version unique, artifact digest, dataset manifest, evaluation reference, activation state |

## Constraints and indexes
- Unique (owner_id,idempotency_key); unique (scan_id,detector,detector_version,attempt_no); unique (scan_id,policy_version); unique notification event/channel/recipient. Foreign keys and state CHECK constraints; nullable score only when score kind/status permits. A deleted job cannot transition.
- Owner history index (owner_id,created_at DESC,id DESC) for cursor pagination; state/deadline for work recovery; unpublished outbox partial index; expiry indexes for payload and observations; unique processed event per consumer. Owner lookup always includes owner in query, not ID alone.
- Use UTC timestamptz, UUID identifiers, parameterized SQL. Use JSONB for bounded structured metadata only when useful; no raw messages or secrets in result JSON.
- Redis data is disposable; Kafka event retention bounded; graph/vector/search derived from reviewed and licensed information. Private embeddings are not shared with public threat index.
- At higher volume evaluate time-based partitioning, but PostgreSQL partitioned unique keys must include partition key; keep idempotency in separately indexed nonpartitioned table if needed. Benchmark query plans before changes.

## Retention defaults (proposed, configurable)
Ephemeral scan payload: delete after terminal completion or within 24h, whichever earlier where feasible; orphan cleanup and retry limits. Scan metadata: 30 days default, user deletion available. Audit metadata: 90 days minimum for beta investigation subject to policy. Backup expiry and deletion propagation explicitly documented; no immediate physical deletion claim for backups. Licensed public threat data follows source terms and expiry. Consent and legal review required before commercial launch.

## Migration plan
Introduce Flyway in Phase 4. Do not assign legacy anonymous scans to real users; keep isolated local schema or purge with explicit local confirmation. Create v1 tables through versioned migrations, test fresh installs and upgrades, use expand/backfill/contract for incompatible schema changes. No destructive migrations on shared environments without reviewed backup and rollback plan. Restore drill before public deployment.
