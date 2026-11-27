# Product and engineering requirements
Priority: P0 core private beta, P1 expanded beta, P2 later product. Every item is a target unless marked implemented in the status section.

| ID | Priority | Requirement | Acceptance criterion |
|---|---|---|---|
| FR-01 | P0 | Account/session lifecycle | Register, sign in/out, revoke session; unauthorized requests fail; credentials never logged |
| FR-02 | P0 | Text, URL, SMS screening | Valid input accepted; malformed and oversized inputs rejected; method and evidence returned |
| FR-03 | P0 | Scan history and deletion | Owners can page their own history and delete; other users cannot infer existence |
| FR-04 | P0 | Risk explanation | Distinguish risk signals, uncertainty, missing evidence and model version; actionable independent verification steps |
| FR-05 | P0 | Background job handling | Accepted scans tracked through terminal status; retries and duplicate delivery do not duplicate results |
| FR-06 | P0 | Privacy controls | Consent recorded where needed, retention enforced, raw payload minimized and deletion tested |
| FR-07 | P0 | Dataset and model pipeline | Licensed inputs, reproducible splits, model artifacts and evaluation reports; no fake metrics |
| FR-08 | P1 | Job/email/rental scam screening | Category-specific indicators, limits and separately evaluated models |
| FR-09 | P1 | Document OCR | Quarantined bounded parsing; evidence without executing embedded content |
| FR-10 | P1 | Threat feeds | Scheduled ingestion with provenance, expiry, moderation, retry and license controls |
| FR-11 | P1 | Fraud graph and similarity search | Bounded traversal of evidence-linked entities; connections not proof of fraud |
| FR-12 | P1 | Feedback/reporting | Explicit submission, moderation, abuse limits; no automatic training on reports |
| FR-13 | P1 | User dashboard | Scan state, accessible evidence, history, deletion; no misleading safe label |
| FR-14 | P2 | Audio and video screening | Consent, bounded uploads, quality checks, independently evaluated models and inconclusive outcomes |
| FR-15 | P2 | Mobile/browser extension | Explicit share or user-initiated scan; minimal permissions; no continuous surveillance |
| FR-16 | P2 | Family alerts | Mutual opt-in; alert metadata only by default; revocation and deduplication |
| FR-17 | P2 | Admin/enterprise API | Separate roles, tenant isolation, audit, throttling and explicit commercial licensing |

## Nonfunctional requirements
| ID | Target | Verification |
|---|---|---|
| NFR-01 | API p95 acceptance below 200 ms at target load (async route, excludes uploads and inference) | k6 with defined request mix and errors |
| NFR-02 | Peak 500 accepted scans/sec burst; 100k scans/day planning volume | sustained and burst tests; report overload behavior |
| NFR-03 | 10k simulated concurrent sessions, 10M synthetic DB records | documented test hardware and data generator |
| NFR-04 | 99.9% monthly availability aspiration | monitor real SLI; not a free-tier promise |
| NFR-05 | Text completion p95 below 3 s at defined worker capacity | queue + inference + result latency |
| NFR-06 | 80% meaningful line coverage target for core code | JaCoCo/pytest reports plus negative paths |
| NFR-07 | Privacy/security | threat-model verification, authorization, no sensitive logs, retention tests |
| NFR-08 | Accessibility | keyboard navigation, contrast, labels, screen-reader scan updates |
| NFR-09 | Recovery | restore drill; proposed beta RPO 24 h/RTO 4 h; adjust after measured restore |
| NFR-10 | Cost | local-first; target $0 cash spend; credit limits and teardown plan |

## Product limits and personas
Student receives fake job offer; consumer receives suspicious text or link; analyst reviews a voluntary report; administrator manages models/feeds without routine raw content access. Non-goals: replacing law enforcement, bank transaction authorization, medical or emergency decisions, definitive identity verification, or guaranteed fraud detection. Real-time calls and automatic mailbox monitoring are not part of P0 and require platform-specific permissions and consent.

## Current status
FR-02 partial: local synchronous TEXT/URL rules and optional SMS model path. FR-07 partial: SMS training script, no verified real artifact. FR-04 partial: evidence labels. FR-01, FR-03 owner enforcement, FR-05, FR-06 retention and all later requirements remain implementation work. NFR targets are not measured.
