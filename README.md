# TrustShield AI

Privacy-conscious digital fraud risk screening. Private, local-first development; no paid resources without approval.

## Development status
Phase 9: training, evaluation, versioned model promotion and inference implementation; local training and runtime verification pending. Phases 3-8 passed core local checks (developer screenshots). No validated real-data model, distributed processing or public deployment yet.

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
See [local setup](docs/local-run.md) and [Phase 3 checklist](docs/phase-3.md) and [Phase 4 migration guide](docs/phase-4.md). See [Phase 5 authentication guide](docs/phase-5.md). See [Phase 6 services guide](docs/phase-6.md). See [Phase 7 DSA guide](docs/phase-7.md). See [Phase 8 data guide](docs/phase-8.md). See [Phase 9 model guide](docs/phase-9.md). Keep the application local; TLS and production security gates are pending. A low risk score is not a guarantee of safety.

## Tester onboarding
See [account onboarding](docs/account-onboarding.md) for separate registration/login screens, profile editing and optional local email verification/recovery. Public access and Google sign-in remain pending.

## Phase 10 distributed processing
See [Phase 10](docs/phase-10.md) for Redis, Kafka, encrypted background inputs, outbox and worker testing. Local runtime verification pending; no cloud deployment.
