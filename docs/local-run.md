# Local preview (Phase 3)
This preview is not authenticated. Keep it on loopback; do not tunnel or deploy publicly. Only Nginx is published. Java, Python and PostgreSQL communicate on separate internal Docker networks. The gateway health route proxies backend Actuator health, including database connectivity. Inference readiness is checked separately by Compose; missing optional SMS model does not make rules unavailable.

## Prerequisites
Docker Desktop running, Docker Compose v2+ (or compatible current release), Git, openssl and Python 3 for the smoke test. ARM64 and AMD64 are intended; actual platform builds require verification. First build needs internet access for container images and dependencies.

## Start
```sh
bash scripts/init-local.sh
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 180
docker compose ps
```
Open http://localhost:8080. If 8080 is busy, change APP_PORT in .env to an unused local port; do not change the 127.0.0.1 bind. Do not change the DB password on an initialized volume without an explicit password migration. The init script never overwrites credentials.
Try TEXT: "Act now and pay an upfront fee using a gift card." Expected rule score 70. This is not a validated fraud probability.

## Verify
```sh
python3 scripts/smoke.py
python3 scripts/smoke.py --restart
```
The second command restarts DB and backend, briefly interrupting service, and verifies the earlier scan survives. Both scripts create harmless test records. Smoke tests do not train the SMS model. Optional trained SMS classifier: see [data and models](data-and-models.md). SMS returns 503 until a local model is generated. Raw datasets and model artifacts are excluded from Git.

## Troubleshooting and stop
```sh
docker compose ps
docker compose logs --tail=100
docker compose down
```
Do not run down -v unless intentionally deleting all local PostgreSQL data. Logs should not be shared without reviewing for secrets. Re-run the build after pulling new code. Compose health checks and restart policy are not a production HA guarantee.
CI uses Java/Python tests and the same smoke script on a clean isolated runner. Confirm actual CI results before claiming tests pass. No cloud deployment in Phase 3.

## Existing volume upgrade (Phase 4)
Follow [Phase 4 migration guide](phase-4.md), including backup before rebuilding. Do not overwrite .env or remove volumes.

## Phase 5 update
The current preview requires authentication; earlier unauthenticated wording is historical. Follow [Phase 5](phase-5.md) for upgrade, login and tests. Still loopback only.

## Phase 6 update
See [Phase 6](phase-6.md) for service refactor, current OpenAPI contract and optional local outage test.

## Phase 7 update
See [Phase 7](phase-7.md) for DSA changes, tests, reference snapshot format and microbenchmark. No migration in this phase.

## Phase 8 update
See [Phase 8](phase-8.md) for offline data preparation. No application database migration. Optional synthetic PostgreSQL load uses a separate local loadtest schema.
