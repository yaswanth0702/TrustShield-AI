# TrustShield AI

Privacy-conscious digital fraud risk screening. Private, local-first development; no paid resources without approval.

## Development status
Phases 1–10 passed core local checks (developer screenshots). Phase 11 combined risk assessment implementation pending runtime verification. Historical holdout models and local distributed system verified; no public deployment.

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
The frontend uses a static Next.js/React/TypeScript export with Tailwind CSS, existing Nginx/API routing and build-generated CSP hashes. See [Phase 12](docs/phase-12.md). Browser verification is pending.

## Phase 13 reviewed relationship graph
Neo4j derived graph, Kafka refresh events, owner-scoped identifier fingerprints, bounded BFS/DFS, union-find and Jaccard overlap. See [Phase 13](docs/phase-13.md). Runtime verification pending.

## Phase 14 multimedia inspection (partial milestone)
See [Phase 14](docs/phase-14.md). Isolated PDF/OCR/QR/audio/video inspection with explicit unassessed authenticity. Deepfake/synthetic-voice classifiers and durable multimedia jobs are not implemented. Runtime verification pending.

## Phase 14B experimental authenticity baselines
See [model training and activation](docs/phase-14b.md). Four trainable CPU baselines, group-separated holdout evaluation and optional read-only model registry. No validated real-world model has been activated; durable media jobs remain pending.

### Phase 14B follow-up
Durable encrypted multimedia job queue and local licensed-dataset preparation utilities: [documentation](docs/phase-14b-jobs.md). New runtime integration tests pending. Real trained authenticity models and independent evaluations remain pending.

### Real benchmark training
[Local training guide](docs/media-real-training.md): CIFAKE and ASVspoof archive adapters, validation-only threshold selection and offline candidate training. The background media queue passed developer local integration and browser tests. No actual benchmark metrics yet.

### Neural multimedia training (research)
[Neural training guide](docs/media-neural-training.md). Native PyTorch training on CPU or Apple MPS, four architectures and separate candidate artifacts. Real results and runtime activation pending; the existing media service is unchanged.

### Voice model improvement and opt-in neural image inference
[Phase 14B v3 guide](docs/media-neural-v3.md): dual-feature residual attention CNN, validation calibration, and independently gated ONNX image export/runtime. Actual v3 training, independent image dataset and enabled runtime verification pending.

### Phase 14B remaining verification
[Final research integration and acceptance checklist](docs/phase-14b-final.md). Image and voice neural candidates passed local historical benchmark gates. Optional voice ONNX export/inference, operator registry activation/rollback and parity tests implemented. Independent datasets, real export, enabled runtime tests and face/video training still outstanding. No neural model activated by this commit.

### Phase 14 full neural paths and remaining validation
[Completion workflow](docs/phase-14-completion.md): all four local research inference paths implemented; reviewed dataset preparation and evidence inventory added. Actual face/video training, independent evaluations and enabled runtime verification remain pending.

### Phase 14 external benchmark run
[Acquisition and evaluation guide](docs/phase-14-dataset-run.md). Local-only bounded acquisition and gated export runner; no automatic model activation.

### Revised Phase 14: image and video transfer models
[Research release scope and GPU notebook workflow](docs/phase-14-release-scope.md). Voice and standalone face deferred; real image/video training and independent evaluation remain pending. No activation gates weakened.
