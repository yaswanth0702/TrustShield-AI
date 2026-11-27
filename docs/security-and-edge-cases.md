# Security and edge cases

## Trust boundaries
Clients and all submitted content are untrusted. Gateway authenticates/limits but each application route checks object ownership. Worker and database credentials have least privilege; service endpoints private. Model artifacts trusted only from verified internal builds with digest and provenance; JSON weights are data, never execute arbitrary serialized objects. External feed contents are untrusted and licensed. No real payment or phone monitoring integrations in P0.

| Threat / edge case | Control | Test / expected behavior |
|---|---|---|
| Empty / whitespace / huge input | DTO + gateway limits, Unicode validation | 400/413, no worker allocation |
| Invalid scheme, malformed host/port, control chars | strict parsing, length caps; preview never fetches | reject, no outbound connection |
| URL scanner SSRF / DNS rebinding | future isolated egress, resolve/check every hop, block internal IPv4/IPv6 and metadata | blocked destinations and redirect fixtures |
| URL with credentials or private query | redact evidence, no raw logs/cache | verify secrets absent |
| Repeated submissions | idempotency key + fingerprint + unique constraint | same job, mismatch 409 |
| Cross-user read/cancel/delete | owner-scoped queries, deny by default | 404 for nonowner, no existence leak |
| Stolen token / brute force | short TTL, revoke refresh, rate limits, MFA where appropriate | expired/revoked token rejected |
| SQL injection / XSS / CSRF | parameterized SQL, text rendering, CSP, cookie CSRF protection if cookies used | security regression suite |
| Malicious upload / archive bomb | quarantine, file signature, decompression and CPU/memory caps; isolated parser | fail safely, cleanup |
| Prompt injection | treat content as data, no privileged LLM tools, evidence-bound output | attempted instruction ignored |
| Conflicting / low confidence model output | policy, abstain/partial, explicit method | no false safe claim |
| Unknown vocabulary / missing artifact | INCONCLUSIVE/UNAVAILABLE; no invented score | expected terminal assessment |
| Drift / poisoning / fake reports | moderated labels, dataset version, holdout, rollback | report not auto-promoted |
| Unicode homoglyphs | normalization, separate original/normalized fields, explain uncertainty | mixed scripts and full-width fixtures |
| Redis outage / cache stampede | bounded fallback, quota fail-closed where necessary, coalescing | bounded DB traffic |
| Duplicate/out-of-order Kafka events | event ID, version, attempt token, idempotent effects | duplicate no extra state/alert |
| Worker crash or long inference | lease expiry, retry budget, dead-letter queue | recovery; no duplicate result |
| Cancel vs completion race | conditional state update; documented winner | single terminal state |
| Queue saturation | quotas, bounded backlog, 429/503 + retry guidance | no unbounded allocation |
| Database outage | rollback, 503; no 202 before commit | no lost accepted job |
| Outbox publish crash | replay, deduplication | eventual event with one business effect |
| Stale threat feed | timestamp, expiry, unavailable evidence | stale not definitive safe |
| Shared host / phone number | provenance, confidence, bounded reviewed links | no accusation from graph edge |
| Secret leak / dependency vulnerability | secret manager, no git secrets, SBOM and image scans | CI checks and rotation |
| Container restart / full disk | persistent volume, resource caps, alarms, backup | recovery or controlled failure |
| Deletion vs retry / backup | tombstone, cleanup, expiry documented | no job resurrection |
| Notification misdelivery | mutual consent, minimal metadata, dedup, revocation | revoked recipient gets no alert |
| Cloud billing overrun | free/credit quota check, alerts, stop resources, no paid upgrade | manual cost gate |

## Security release gates
Authentication, object-level authorization, request limits, encrypted transport, no private data in logs, deletion and consent tests, dependency/secret scans, safe file isolation, model provenance, documented restore, incident contact and abuse controls. Critical/high unresolved issues block public release. OWASP-oriented testing is defensive and only on our authorized systems; do not open known malicious URLs during tests. External security assessment is needed before making enterprise assurance claims.
