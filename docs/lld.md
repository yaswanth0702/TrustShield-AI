# Low-level design

## Java packages (target)
com.trustshield.api (controllers, request/response DTO, problem mapping); identity (session, authorization); scan.domain (Scan, ScanState, Evidence, RiskAssessment); scan.application (ScanService, orchestration); scan.persistence (ScanRepository, OutboxRepository); detector (Detector strategy, registry, adapter); intelligence (source adapters, normalization, graph); notification; configuration. Move existing monolithic ScanController incrementally with regression tests.

```mermaid
classDiagram
 class ScanController {
   +submit(request,principal)
   +get(id,principal)
   +cancel(id,principal)
 }
 class ScanService {
   +accept(owner,request,key)
   +get(owner,id)
   +cancel(owner,id)
 }
 class ScanRepository {
   <<interface>>
   +findOwned(owner,id)
   +insertWithOutbox(scan,event)
   +transition(id,version,state)
 }
 class Scan {
   +UUID id
   +UUID ownerId
   +ScanState state
   +long version
   +transition(next)
 }
 class Detector {
   <<interface>>
   +analyze(input,context) DetectionResult
 }
 class DetectorRegistry {
   +resolve(type)
 }
 class TextDetector
 class UrlDetector
 class SmsDetector
 class RiskEngine {
   +aggregate(results,policy)
 }
 class Evidence {
   +String code
   +String source
   +String version
 }
 class Worker {
   +process(event)
 }
 ScanController --> ScanService
 ScanService --> ScanRepository
 ScanRepository --> Scan
 Worker --> DetectorRegistry
 DetectorRegistry --> Detector
 Detector <|.. TextDetector
 Detector <|.. UrlDetector
 Detector <|.. SmsDetector
 Worker --> RiskEngine
 RiskEngine --> Evidence
 Worker --> ScanRepository
```

## State machine
```mermaid
stateDiagram-v2
 [*] --> QUEUED
 QUEUED --> RUNNING: claim
 QUEUED --> CANCELLED: cancel
 RUNNING --> QUEUED: retry with new attempt
 RUNNING --> COMPLETED: result committed
 RUNNING --> FAILED: terminal failure
 RUNNING --> CANCELLED: cancel wins CAS
 QUEUED --> EXPIRED: deadline
 RUNNING --> EXPIRED: deadline
 COMPLETED --> [*]
 FAILED --> [*]
 CANCELLED --> [*]
 EXPIRED --> [*]
```
Assessment status is separate: AVAILABLE, PARTIAL, INCONCLUSIVE or UNAVAILABLE. A completed scan may be inconclusive. Store no numerical score when no assessment is available in v1. State transitions use optimistic version and attempt token; late callbacks after cancel, expiry or reassignment cannot overwrite result. Retry bounded by attempts/deadline, exponential backoff with jitter. Deletion is separate from execution state and tombstones block late resurrection.

## Algorithm traceability
| Algorithm | Integration | Complexity / invariant | Verification |
|---|---|---|---|
| Hash map/set | evidence deduplication | average O(1) lookup; preserve distinct sources | repeated evidence fixture |
| Trie / Aho-Corasick | text phrase matching (implemented) | scan O(text length + matches), precompute automaton | overlaps, Unicode, word boundaries |
| Levenshtein | candidate lookalike domain comparison (function implemented, integration pending) | O(mn), O(min(m,n)) space; cap candidate lengths/count | identical, empty, Unicode policy |
| Heap | bounded worker scheduling | O(log n) enqueue/dequeue; stable tie, aging/reheap | starvation, overflow |
| Sliding window / deque | local request limit | amortized O(1); monotonic clock | boundaries and clock jumps |
| Redis sorted set / script | distributed quota | O(log n) typical insertion; atomic prune/count/admit | concurrent clients |
| Bloom filter | public threat snapshot | O(k), positive needs DB verification; freshness check | false-positive verification, stale snapshot |
| LRU + linked list/hash map | bounded local public cache | average O(1); TTL/version separate | eviction, race, expiry |
| BFS/DFS adjacency list | bounded fraud entity traversal | O(V+E) visited subgraph | cycles, max depth/node count |
| Union-find | batch components of reviewed strong links | amortized inverse Ackermann; not for arbitrary deletion | transitive links, rebuild |
| Cosine/HNSW | optional semantic retrieval | approximate recall/latency measured | relevance, version mismatch |
| Topological sort | optional detector DAG | O(V+E); reject cycles | dependency failure |
| SHA-256/HMAC | integrity/idempotency | O(input length); HMAC for private payload digest | stable keys, mismatch |
| Backoff | worker recovery | bounded retries/jitter | deterministic fake clock |

Design patterns: strategy/registry for detectors, adapter for feeds, repository for persistence, state machine for lifecycle, chain for validation, circuit breaker for dependencies, observer via domain events, builder for report, dependency injection. Add only when needed; PostgreSQL indexing and Kafka internals use mature implementations, not custom production replacements.

## Concurrency and limits
Accept requests transactionally with unique (owner_id, idempotency_key), scoped HMAC of normalized request, and quota. Same key and same fingerprint returns original job; mismatch 409. Claim with lease + version, recover expired leases, conditional completion. At most one committed assessment per scan and policy version. Bounded queues, per-tenant quotas, deadlines and cancellation. Worker pools separate expensive media from text. No cross-tenant caching of private data. Unit tests use fake clock, deterministic fixtures and concurrency barriers; integration tests use real database constraints.

## Risk and model interface
DetectorResult includes status, detector/version, evidence codes, optional score, scoreKind, latency, quality and source timestamps. The aggregation policy is versioned and validates ranges. Do not average spam and fraud probabilities. Rule scores are ordinal indicators, spam scores are uncalibrated unless validated, and missing models produce unavailable rather than safe. Explanations reference observed evidence; no LLM is required for the first release.

## Phase 7 implementation status
See [Phase 7](phase-7.md) for actual algorithm integrations and tested foundations. Graph traversal, union-find, aging heap and topological sort are not yet wired to production services. Threat feed and distributed quotas remain pending.
