# Private web-first release preparation

## Phase 17. Security and recovery

The local preflight verifies loopback exposure, container restrictions, secret separation, deferred model flags, anonymous access and cross-account isolation. It runs as part of `bash scripts/verify-release.sh`. In disposable CI, a PostgreSQL custom-format backup was restored to a separate network-isolated container. The synthetic account, Flyway history and database constraint suite passed. Real backups require restricted storage and encryption.

The private release workflow inventories all nine images and saves the package lists and findings for seven days. High and critical scanner matches fail the release check. Package-level matches require vendor and applicability review. A passing functional suite does not authorize exposure to external testers.

## Phase 18. Scale

The 1b70df4 release run exercised ten async jobs with p95 acceptance of 603 ms and observed completion of 3.01 s. A 10M-row synthetic metadata benchmark took 24.24 s on that runner. The pre-cloud workflow separately tests 10M synthetic rows on the migrated application table. The workflow logs contain insert duration, relation size and the owner-history query plan. Large-scale API concurrency remains unmeasured.

## Phase 19. Orchestration and reproducibility

Compose runs the full stack. The Kubernetes rehearsal deploys the inference image in a disposable kind cluster and checks the service health endpoint. Web and mobile installs use npm lockfiles. Terraform uses the committed Azure provider lock. The pre-cloud rehearsal packages the running image IDs, imports the archive and tests the private staging entry point with image pulling and building disabled.

## Phase 20. Azure boundary

Terraform can plan an isolated VM, or a VM reachable over SSH from one existing private management host using optional peering. The latter requires authorized changes in both networks and a reviewed host image or private bootstrap procedure. The default plan has no public IP. CI uses a mocked provider and disposable SSH key. A real plan still needs the target subscription, region, available quota, VM size, network details and cost approval.

The [pre-cloud guide](pre-cloud.md) covers the image bundle and staging rehearsal. Before any Azure rollout, review the current image report and the actual subscription plan. Public traffic, TLS, verified email, independent security review and retention sign-off are separate from the loopback-only release.
