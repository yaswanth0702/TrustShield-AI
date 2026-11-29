# Account onboarding update
Separate sign-in and registration views, full name, password confirmation, length guidance, show/hide, local preview terms and profile editing. Existing accounts and legacy local API test clients remain compatible; the enhanced form requires full name, confirmation and consent. The local terms/privacy notice is not reviewed for a public service. No external account is created by the application.
Default mode is loopback-only and email verification is disabled; Google sign-in is explicitly unavailable. Optional Mailpit overlay enables verification and recovery for local test accounts. Mailpit captures emails; it does not deliver them to actual email addresses. Use only dummy addresses and disposable passwords. Never expose Mailpit publicly or use it on a shared machine. 
```bash
git pull --ff-only
bash scripts/backup-db.sh
docker compose up --build -d --wait --wait-timeout 180
python3 scripts/onboarding-test.py
python3 scripts/phase9-test.py
```
Then open http://localhost:8080 and select Create account.
Optional local email testing:
```bash
docker compose -f docker-compose.yml -f compose.email-test.yml up -d --wait --wait-timeout 180
```
Open http://localhost:8080 and use a new dummy account. Open http://localhost:8025 to read its 8-digit code. Verify using the same account password. Sign out and use Forgot password to request a reset code; after resetting, old sessions should be invalid and the new password should work. Codes are HMAC-protected, valid for 10 minutes, with five guesses, a 60-second resend interval and local rate limits. Code issuance is generic and mail failures are not exposed to callers. Password reset revokes sessions and outstanding codes. Verification is required for sign-in and active sessions in email-enabled mode; existing unverified accounts must verify with their original password. Revert to default local mode with:
```bash
docker compose -f docker-compose.yml -f compose.email-test.yml stop mailpit
docker compose up -d --wait --wait-timeout 180
```
Do not delete volumes. Default-mode regression tests require email mode off. SMTP integration uses configurable host/port/from/auth and mandatory STARTTLS by default; actual provider setup and isolated outbound network are not included. The base Compose explicitly disables mail. Google OIDC needs a configured client, issuer/audience/nonce validation and explicit account-linking policy; not implemented. Public HTTPS needs deployment, domain/URL, production secrets, verified mail sender, review of privacy/terms, distributed abuse limits, and security testing. Never expose this local preview or reuse its unverified account database for a public release. Maven/Docker and mail integration still need runtime verification.

## Local verification record
Registration and sign-in confirmed in browser; onboarding and model integration test output passed twice. Optional email capture mode, password recovery, Google sign-in and public deployment are not verified or complete.
