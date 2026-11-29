# Phase 12: Professional web workspace
Static Next.js (Pages Router), React, TypeScript and Tailwind CSS with custom theme tokens. Multi-stage frontend Dockerfile serves the static export through the existing unprivileged Nginx service. No additional runtime container, no DB migration, no model retraining. Existing backend API, local preview terms, optional email verification/reset, profile, history deletion, six modes and async jobs remain intact. The original HTML/JS/CSS remain in the repository as legacy reference, not copied to the final image. The web workspace has a responsive landing/sign-in/register view, overview metrics based on latest 20 actual records, scan workspace, detector reports, filtered recent history, polling jobs, profile and light/dark themes. No fabricated global analytics, no unsafe probability aggregation. Search is limited to loaded metadata, not raw scan text. Dashboard is client-side navigation on a single route; refresh requires signing in again. Access/refresh tokens stay only in memory; theme preference alone is saved in localStorage. Same-origin requests with generated CSP hashes for static inline scripts/styles, no unsafe-inline script allowance. No new external asset hosts. No Google sign-in or public access. Production security/accessibility review and provider delivery remain pending.
## Local startup
Run from repository root:

```bash
git pull --ff-only
docker compose up --build -d --wait --wait-timeout 240
```
Open http://localhost:8080 and hard refresh. Test existing login or create a new test account. Node is installed inside the frontend build; local Node 22 only needed for Playwright below. For dependency resolution the first build needs npm registry access. Direct dependencies pinned; transitive lockfile generation requires a network-enabled npm installation (not available in author environment). Commit a reviewed package-lock.json after verifying the build; Docker switches to npm ci when it exists. No dependency audit or browser test result claimed until executed.

```bash
cd frontend
npm install
npx playwright install chromium
npm run typecheck
npm test
```
For a non-default app port set TEST_BASE_URL=http://127.0.0.1:PORT. Run only against default local email-disabled mode. The browser test registers a disposable account, checks login, synchronous rule and combined scans, filtering, background job, profile, theme, mobile width, deletion and logout; it adds test fixtures. CI includes browser tests on built Compose app without trained models; combined reports allow partial results. Run Phase 11 regression and smoke after frontend change. Build, actual browser compatibility, CSP hydration and tests remain unverified until local/CI execution. Phase 11 combined sync/async tests passed per user screenshot; final chained regression completion was not shown.

## Local verification
Developer screenshots confirm seven healthy services, successful static build, smoke/onboarding/Phase 11 compatibility, TypeScript check and one Playwright end-to-end test passed (6.5 seconds total). npm install reported zero known vulnerabilities at installation. Broader browser and production security tests remain outstanding. Core Phase 12 gate passed.
