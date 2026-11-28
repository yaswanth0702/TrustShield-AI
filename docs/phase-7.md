# Phase 7: data structures and algorithms
## Integrated behavior
- Existing trie/Aho-Corasick phrase matcher uses Unicode NFKC/casefold and whole-word boundaries, with a hash set for unique phrase hits. Repeated phrases are not scored multiple times.
- URL scanner canonicalizes hostnames and applies bounded Levenshtein comparison to the last two labels against five reference domain spellings. Only one-edit candidates with the same suffix qualify; this is not public-suffix parsing, identity verification or an exhaustive homograph detector. URL strings are never fetched. Legitimate domain names are not an allowlist.
- Sparse term-frequency cosine compares text against three authored illustrative templates (minimum 8 distinct query words, threshold 0.85). Similarity contributes 15 heuristic points; one-edit domain resemblance adds 25. These weights are unvalidated, not probabilities. Rules report heuristic-v2; backend accepts v1/v2 and historical results stay unchanged.
- Optional local threat snapshot uses a Bloom filter as a negative prefilter, then exact hash-map verification. Positive verified public references use a bounded thread-safe LRU (256 entries). Never cache submitted unknown/private content. In-memory dictionary is authoritative for that snapshot only; a dictionary alone may be faster and smaller in overhead at this scale. Benchmark both; no claim of speedup. A match adds 25 heuristic points, not a definitive fraud label.
- Java login/register/refresh limiters use exact rolling 60-second windows via deque + hash map. Per-operation global cap bounds accepted events and tracked accounts. Synchronization ensures atomic admission; amortized O(1), worst-case expiry O(window size). Existing caps unchanged. Local only; no distributed quota claim.
## Tested foundations (not live production features)
BFS and DFS with depth/node/edge limits, union-find by size/path compression, Kahn topological sorting, bounded aging heap with stable FIFO ties. These utilities are tested on synthetic fixtures and reserved for Phase 10 job scheduling, Phase 13 graph processing and future dependency orchestration. No fake live fraud graph or Kafka integration.
## Complexity
| Algorithm | Time | Extra space / notes |
|---|---|---|
| Aho-Corasick | O(L+z) search after preprocessing | trie, failure links, inherited outputs; L normalized input, z matches |
| HashMap/HashSet | average O(1) lookup | O(n), not worst-case constant |
| Levenshtein | O(m*n) per candidate | O(min(m,n)); five bounded references |
| Bloom | O(k) probes plus hashing | m bits; false positives always verified |
| LRU | average O(1) get/put | O(capacity), lock-protected |
| Sparse cosine | O(a+b) | O(1) beyond vectors; text tokenization O(L) |
| Sliding window | amortized O(1) | O(global cap); lock serializes admission |
| BFS/DFS | O(V+E) on visited subgraph | O(V), node/edge budgets; DFS depth is traversal-path depth, not shortest path |
| Union-find | amortized O(alpha(n)) | O(n); no arbitrary deletion |
| Topological sort | O(V+E) | O(V+E), cycle rejection |
| Aging heap | O(log n) push/pop | O(capacity); static rank = enqueue time + priority*quantum, equivalent to common linear aging slope |
## Data and safety
By default no threat domains are loaded. To test a synthetic reference, optionally create models/threat-domains.json (ignored by Git):
```json
{"version":1,"records":[{"domain":"risk.example","source":"synthetic fixture"}]}
```
Restart inference to load a changed file. Only supply approved public reference domains, not user content. No live feed, expiry metadata or source authentication yet; the result explicitly calls for provenance/freshness checks. Phase 8/10 will build verified ingestion and expiry controls. Snapshot max 100k entries / 16 MiB; duplicate/invalid entries fail initialization. Remove the synthetic fixture before normal use. The default end-to-end tests assume no custom entries overlapping their fixtures.
## Verification commands
```bash
git pull --ff-only
docker compose up --build -d --wait --wait-timeout 180
python3 scripts/smoke.py --restart
python3 scripts/phase4-test.py
python3 scripts/phase5-test.py
python3 scripts/phase6-test.py --outage
python3 scripts/phase7-test.py
docker compose exec -T inference python /app/benchmark_dsa.py --size 10000
```
Maven tests run during backend build. Python tests run via CI or locally in an isolated test container: docker compose run --rm --no-deps -v "$PWD/ai-services:/tests:ro" -w /tests inference python -m pytest -q -p no:cacheprovider. Tests include Bloom forced false positive, LRU eviction/concurrency, Unicode, host validation, graph cycles/work limits, priority aging, template similarity, sliding-window boundary and concurrent caps. Benchmark uses reserved synthetic domains and fixed seed 42, reports timings, Bloom false positives, size and dictionary baseline. These are microbenchmarks, not production throughput, ML accuracy or 10M-record validation. Full integration and measured results must be observed before closing Phase 7.

## Verification record
Developer screenshot: 25 Python tests passed, one AnyIO deprecation warning; API/regression and outage recovery passed. ARM64 Docker, Python 3.12.16, seed 42: 10,000 synthetic references, index build 58.33 ms, 20,000 verified lookups 31.973 ms vs dictionary 1.048 ms, 122/10,000 Bloom false positives, 11,982 Bloom bytes, 1,000 patterns, automaton build 0.893 ms, 10,000 phrase scans 16.447 ms, heap benchmark 7.733 ms. Dictionary alone was faster in this in-memory workload; no production speedup claim. Graph and scheduling integration remain later work.
