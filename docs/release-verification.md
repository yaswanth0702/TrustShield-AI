# Local release verification

From the existing TrustShield Git checkout, these commands locate the repository even when the terminal is open in a subdirectory.

```bash
cd "$(git rev-parse --show-toplevel)"
git status -sb
git pull --ff-only origin main
bash scripts/init-local.sh
docker compose up --build -d --wait --wait-timeout 300
bash scripts/verify-release.sh
```

Use the pull command on the local `main` branch. A divergent branch or a conflicting local edit needs review before continuing. Keep the existing `.env` and database volume. The checks create synthetic local accounts, jobs and scans.

The runner tests the extension, checks popup syntax, verifies local security settings, measures a 100,000-row temporary PostgreSQL table, submits ten async jobs and runs the authenticated web smoke test. It stops on the first failure. The benchmark prints table size, the query plan and timings. The async check prints acceptance and observed completion times. Record those values with the commit, host and container limits when reporting results.

## Verification record

| Area | Evidence | Remaining work |
| --- | --- | --- |
| Compose | Operator screenshot shows five application images built and all nine services healthy. | Clean GitHub-hosted Compose startup and the complete release runner passed at b23d406. |
| Extension | Five Node tests passed against main at `84b4e54d`. Popup syntax passed. | Chromium popup sign-in, consent, scan and logout passed at 1b70df4. Manual toolbar capture in Chrome and Edge remains open. |
| Security and recovery | The local release preflight checks container settings, secrets, anonymous requests and account isolation. | Preflight and isolated restore passed at b23d406. The first inventory found high and critical matches. Recheck the private reports after dependency updates. |
| Performance | The runner exercises 100,000 synthetic metadata rows and ten jobs. | At b23d406 the ten-job p95 was 523 ms for acceptance and 3.12 s for observed completion. The 10M synthetic metadata run also passed. The [pre-cloud benchmark](pre-cloud.md) now measures the migrated scan table separately. |
| Orchestration | Compose setup, the inference-only Kubernetes manifest and Terraform configuration are in the repository. | Inference rollout, service health and Terraform validation passed at b23d406. The pre-cloud workflow also tests private access choices with a mocked provider. A subscription-specific plan remains pending. |
| Cloud staging | No deployment has been verified. | Review credits, costs and private management access before approving Azure changes. |
| Mobile and media | Mobile bundles passed according to the operator. Media inspection works within the scope of the Phase 14 closeout. | Native simulator acceptance and learned image, video and voice detection were deferred. |

The release workflow also backs up the disposable CI database and restores it into a network-isolated PostgreSQL container. It verifies a synthetic account and runs the database constraint suite against the restored copy. The workflow measures 10M rows in the synthetic metadata table after checking runner disk space, exercises the inference deployment in a temporary kind cluster and saves image inventories and vulnerability reports for seven days. High and critical matches require review. The Mac runner uses the smaller 100,000-row workload.

## Browser check

With the default local stack running on port 8080 and the frontend test dependencies installed, run the following from the repository root.

```bash
cd frontend
npx playwright install chromium
npm test -- tests/extension.spec.ts
```

The test opens the unpacked extension in Chromium with a temporary profile, registers a synthetic account, signs in, checks the consent requirement, submits a text scan and signs out. The regular frontend Playwright suite also discovers this test. Use the toolbar instructions in [Phase 16](phase-16.md) to check active-tab capture.

## Project walkthrough

For a demo, sign in with a disposable local account, submit a background text scan, follow the job to completion in History, inspect the detector results and delete the scan. PostgreSQL owns the durable job state. The outbox and Kafka decouple submission from worker processing. Distinguish submission latency from time to a visible result when explaining the benchmark. For the broader release requirements, see [phases 17–20](phases-17-20.md) and the [phase gates](decisions-and-roadmap.md).
