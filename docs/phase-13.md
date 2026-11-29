# Phase 13: reviewed relationship graph

This milestone adds a local Neo4j Community 5.26 service and graph-specific Kafka topic. It is a private reviewed relationship explorer, not a fraud-network classifier. Users explicitly associate a completed owned scan with up to three domain or template identifiers. Existing scan modes remain unchanged, including risk levels and scores. The graph is not automatically populated from scan content. Never enter real secrets, personal information, or message bodies; use non-sensitive template labels. A domain is a bare host, not a URL; normalization case-folds, converts IDN to ASCII, strips a final dot and rejects IPs/paths. Template labels are NFKC/case/space normalized. Owner- and type-scoped HMACs reuse the existing scan HMAC key with domain separation. Raw reviewed labels are not intentionally persisted, but this is pseudonymization rather than anonymity; backups may retain fingerprints. No cross-account correlation, external threat feeds, entity resolution from unreviewed data, fuzzy/semantic retrieval, automated campaign verdict or real-world fraud accuracy claim.

## Architecture and reliability

PostgreSQL V9 stores reviewed links and per-owner revision, and inserts a durable graph event in the same transaction. Identical reviews are no-ops. Replacing a review is explicit; empty list removes links. A trigger removes links and enqueues refresh when a scan is soft-deleted. The worker publishes event IDs (owner UUID as partition key) to trustshield.graph.review.v1; Kafka never carries raw identifiers. Consumer takes a consistent PostgreSQL snapshot then rebuilds that owner's bounded Neo4j subgraph transactionally, guarded by monotonic revision and owner lock. Older deliveries cannot overwrite newer revisions. Mark events complete only after projection commit, retry pending events after 10 seconds, coalesce completed revisions. A graph read compares Neo4j revision and link set with PostgreSQL and rechecks revision before returning; stale/missing projection returns PENDING without nodes. Neo4j connection errors return UNAVAILABLE; normal scanning does not depend on Neo4j. Rebuild endpoint increments revision and queues a fresh projection. Retain the graph volume and GRAPH_PASSWORD; restoring an older PostgreSQL backup requires separately reconciling/recreating the derived graph store under controlled recovery, not deleting the primary database. Event history and backup retention are deferred to production security phase. Graph reads/writes have local rate limits (60/20 per owner/minute, 300/120 global); not distributed quotas.

## DSA and limits

Bipartite adjacency lists (scan/entity), BFS shortest-hop neighborhood, DFS within the same BFS-defined radius, union-find with path compression and union by size for connected groups, Jaccard intersection/union of reviewed identifiers for direct similarity. A shared identifier is not proof of common control or fraud. Cluster summaries and similarity consider the full owner graph, not only displayed nodes. Limit 100 reviewed scans, 3 links per scan, 300 total links, 50 visible nodes, 4 hops; no unbounded graph traversals. Full rebuild is deliberately small and bounded. No graph performance claim.

## Local verification

From repo root:

```bash
cd ~/TrustShield-AI
git pull --ff-only && bash scripts/test-init-local.sh && bash scripts/init-local.sh
bash scripts/backup-db.sh && docker compose config --quiet && docker compose up --build -d --wait --wait-timeout 300
python3 scripts/phase13-test.py --outage
python3 scripts/smoke.py && python3 scripts/phase11-test.py && python3 scripts/phase10-test.py --outage
```
Tests intentionally stop Neo4j and other dependencies; use local preview only. Graph service has no published ports. Open http://localhost:8080, sign in, create two saved scans, select Relationship graph, explicitly review the same example.invalid domain on each, then view the group and choose a scan for BFS/DFS and overlap. Run frontend tests after rebuilding:

```bash
cd ~/TrustShield-AI/frontend
export PATH="$(brew --prefix node@22)/bin:$PATH"
npm run typecheck && npm test
```
No new frontend dependencies. Preserve .env, existing model artifacts and volumes. If Neo4j startup exceeds memory available to Docker Desktop, adjust local Docker resource limits rather than using paid hosting. Full Docker/Neo4j/Maven/Playwright tests not yet executed by author. Semantic retrieval is optional and deferred. Core Phase 12 verified by developer screenshot; Phase 13 is a local preview only.

## Local verification
Developer screenshots confirm eight healthy services, reviewed links, normalization/deduplication, BFS/DFS, Jaccard, connected clusters, owner isolation, Kafka redelivery, deletion fencing, reviewed link removal, Neo4j outage and recovery, durable review, scan isolation, explicit rebuild, prior core regressions, TypeScript and one Playwright test (8.3 seconds total). Core Phase 13 local gate passed.
