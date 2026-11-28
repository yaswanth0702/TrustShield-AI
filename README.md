# TrustShield AI

Privacy-conscious digital fraud risk screening. Private, local-first development; no paid resources without approval.

## Development status
Phase 7: integrated detection algorithms and sliding-window quotas; graph and scheduling foundations implemented; runtime verification pending. Phases 3-6 passed local regression and service recovery tests (developer screenshots). No validated real-data model, distributed processing or public deployment yet.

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
See [local setup](docs/local-run.md) and [Phase 3 checklist](docs/phase-3.md) and [Phase 4 migration guide](docs/phase-4.md). See [Phase 5 authentication guide](docs/phase-5.md). See [Phase 6 services guide](docs/phase-6.md). See [Phase 7 DSA guide](docs/phase-7.md). Keep the application local; TLS and production security gates are pending. A low risk score is not a guarantee of safety.
