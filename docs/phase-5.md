# Phase 5: Authentication and authorization
## Implemented
Spring Security stateless bearer authentication; BCrypt cost 12, 12-character minimum and 72-byte maximum; normalized unique email; public registration always USER; generic invalid-credential responses. HS256 JWT via Spring/Nimbus, separate 256-bit signing key, issuer/audience/type/expiry validation, 10-minute access tokens. Sessions expire after seven days; database stores only SHA-256 hashes of 256-bit opaque refresh secrets. Rotation locks the session; known spent token replay revokes the session family; logout revokes access and refresh tokens. Active session and account role checked on every authenticated request. No cookie auth, no persistent browser token storage; tokens are held in memory, page reload signs out locally. UI single-flight refresh avoids concurrent refresh replay; old access tokens remain valid until expiry while session active. Local in-memory rate limit (8 logins/account/min, global 120; registration 5/account and 60 global; refresh 30/session and 240 global); limits are not distributed and reset on process restart. Email ownership verification, password recovery, MFA, distributed quotas, session cleanup and production key rotation are later work.
## Storage and privacy
V4 adds used refresh token hashes and assessment metadata; public legacy tables unchanged. Owner-ready app_v1 is now used for all authenticated scans. No anonymous scan endpoints. No association of old records with new accounts. Existing /api/scans remains synchronous, with optional client key, scoped by owner, and authenticated read/history/delete. Deletion erases evidence and assessment, retains tombstone with scoped key/fingerprint to block replay; retention cleanup remains future work. V1 asynchronous API, cursor pagination, Kafka and outbox publishing not yet implemented. Roles are enforced for /api/admin/status and /api/analyst/status; no admin console or public elevation endpoint. Do not expose over internet: local loopback HTTP, no TLS or production hardening.
## Endpoints
POST /api/auth/register (201, 409 duplicate, 400 invalid, 429 limited); POST /api/auth/login (200 tokens); POST /api/auth/refresh (200 rotated tokens); GET /api/auth/me (200 account); POST /api/auth/logout (204); POST /api/scans (201); GET /api/scans and /api/scans/{id} (200, 404 for missing/nonowner); DELETE /api/scans/{id} (204/404). All non-public routes require bearer JWT. Invalid tokens 401, wrong role 403. History bounded to 100 recent items. Register with unique test email and password.
## Local upgrade
```bash
git pull --ff-only
bash scripts/init-local.sh
bash scripts/backup-db.sh
docker compose up --build -d --wait --wait-timeout 180
python3 scripts/smoke.py --restart
python3 scripts/phase4-test.py
python3 scripts/phase5-test.py
```
The tests add harmless fixture accounts/scans. The role test uses a newly created disposable user and restores ordinary role/status, revoking its sessions. Never run these tests against production. The backup preserves existing data; never remove the volume. Browser at http://localhost:8080. No cloud resources or paid services provisioned. Java, database and browser execution must be verified; implementation is not proof of security.

## Verification record
Developer terminal screenshot confirms Docker build, all four healthy containers, smoke/restart, database regression, registration/login, owner isolation, role checks, refresh rotation/replay, concurrent refresh, logout and rate limiting passed twice. Local Phase 5 gate passed; production security remains pending.

## Phase 7 update
The login/register/refresh limiter now uses an exact rolling window rather than fixed windows; caps unchanged. See [Phase 7](phase-7.md).
