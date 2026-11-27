# TrustShield AI

Privacy-conscious digital fraud risk screening. Private, local-first development; no paid resources without approval.

## Development status
Phase 4: Flyway database implementation and verification scripts committed; runtime migration tests pending. Phase 3 local Docker build and smoke/restart passed on the developer Mac (reported screenshot). The current preview supports synchronous TEXT and URL heuristic screening and optional SMS classification after local training. No validated real-data model, authentication, distributed processing or public deployment yet.

## Design documentation
- [Architecture overview](docs/architecture.md)
- [Requirements and acceptance criteria](docs/requirements.md)
- [High-level design](docs/hld.md)
- [Low-level design and algorithms](docs/lld.md)
- [Database design](docs/database-design.md)
- [Target API contract](docs/api-v1.yaml)
- [Security and failure handling](docs/security-and-edge-cases.md)
- [Data and model reproducibility](docs/data-and-models.md)
- [Deployment and verification plan](docs/deployment-and-testing.md)
- [Architecture decisions and phase gates](docs/decisions-and-roadmap.md)

## Run the existing local preview
See [local setup](docs/local-run.md) and [Phase 3 checklist](docs/phase-3.md) and [Phase 4 migration guide](docs/phase-4.md). Do not expose it publicly: the preview has no authentication. A low risk score is not a guarantee of safety.
