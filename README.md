# TrustShield AI

Privacy-conscious digital fraud risk screening. Private, local-first development; no paid resources without approval.

## Development status
Phases 1–13 core local workflows have passed operator-reported checks. Phase 14 is closed for the scoped multimedia inspection and durable media job milestone; learned multimedia authenticity research is deferred. No public deployment. See the [Phase 14 closeout](docs/phase-14-closeout.md) for evidence and limitations. Phase 15 mobile bundles passed as reported; native tests deferred. Phases 16–20 release preparation added; not deployed.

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
See [Phase 10](docs/phase-10.md) for Redis, Kafka, encrypted background inputs, outbox and worker testing. Core local runtime verification passed; no cloud deployment.

## Phase 11 risk aggregation
See [Phase 11](docs/phase-11.md) for combined assessments, independent score semantics, detector provenance and partial results.

## Phase 12 web workspace
The frontend uses a static Next.js/React/TypeScript export with Tailwind CSS, existing Nginx/API routing and build-generated CSP hashes. See [Phase 12](docs/phase-12.md). Operator browser and typecheck verification passed.

## Phase 13 reviewed relationship graph
Neo4j derived graph, Kafka refresh events, owner-scoped identifier fingerprints, bounded BFS/DFS, union-find and Jaccard overlap. See [Phase 13](docs/phase-13.md). Operator local graph and recovery checks passed.

## Phase 14 multimedia inspection (scoped milestone closed)
[Closeout and verification record](docs/phase-14-closeout.md). Authenticated bounded multimedia inspection, PDF/OCR/QR, redaction and durable encrypted media jobs passed the reported local checks. Media authenticity remains unassessed when no model is active.

### Phase 14 research follow-up (deferred)
- [Multimedia inspection](docs/phase-14.md) and [durable media jobs](docs/phase-14b-jobs.md).
- [Baseline research](docs/phase-14b.md), [real training](docs/media-real-training.md), [neural training](docs/media-neural-training.md), [voice v3](docs/media-neural-v3.md) and [registry acceptance](docs/phase-14b-final.md).
- [Neural completion workflow](docs/phase-14-completion.md) and [external evaluation](docs/phase-14-dataset-run.md). Existing image and voice candidates failed independent evaluation and remain inactive.
- [Improved image and video transfer models](docs/phase-14-release-scope.md): code and GPU notebooks retained; actual training, independent evaluation and enabled inference deferred. Native Terminal training is preferred when resumed.

## Next milestone
Private web-first staging preparation. See [architecture decisions and phase gates](docs/decisions-and-roadmap.md).

## Phase 15 mobile preview
[Mobile setup and acceptance](docs/phase-15.md). React Native/Expo client added for local simulators. Mobile unit checks and bundle exports are separate from deferred native simulator acceptance.

## Phase 16 browser extension
[Local extension guide](docs/phase-16.md). Chromium login, consent, scan and logout passed. Manual browser toolbar capture remains open.

## Phases 17–20
[Security, scale, orchestration and Azure staging preparation](docs/phases-17-20.md). The local stack and recovery tests passed. The image scan and cloud approval remain release gates.

## Local release verification
[Run the release checks](docs/release-verification.md) or [rehearse private staging before Azure](docs/pre-cloud.md).

## Phase 21 release acceptance
[Release acceptance record and interview notes](docs/phase-21-release-record.md). This is a pre-release record, not production sign-off.
