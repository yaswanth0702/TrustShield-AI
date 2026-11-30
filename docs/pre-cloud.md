# Pre-cloud rehearsal

The pre-cloud run uses disposable Linux runners. Its application-schema job applies the project's SQL migrations to PostgreSQL 16, loads 10 million synthetic rows into `app_v1.scans` for 10,000 synthetic owners and times an indexed history query. To reproduce a large read workload on the hosted runner, PostgreSQL loads the fixture between its pre-data and post-data restore phases. It restores the migrated indexes and validates constraints before the query. Fixture load time does not measure application write throughput. The test records table and index size, the query plan and elapsed times. It bypasses HTTP, Kafka and the workers. The separate ten-job API benchmark measures those paths at low concurrency.

The static job validates Terraform and plans against a mocked Azure provider. It tests refusal without credit approval, the private NIC, disabled default outbound access and the inbound deny rule. It uses a throwaway SSH key and requires no Azure login. The Kubernetes job tests the inference service. Compose runs all nine services on the VM staging path.

## Stage images for a private host

On a clean checkout of the reviewed commit, start Compose and run the release checks. Package on Linux with the same CPU architecture as the prospective VM. The package contains the running images and their identities. Environment files, database volumes and host model directories stay on the build machine.

```bash
python3 scripts/staging-images.py pack /absolute/new/bundle
```

Record the printed manifest SHA-256 and the commit in a trusted release record. Transfer that bundle and a clean checkout of the same commit through an approved private management channel. The host needs Docker Engine with Compose, Python 3, OpenSSL, Bash and Git. The default Terraform plan closes inbound access. For offline staging, select a reviewed prebuilt host image with `host_image_id` and configure `management_peer` with an existing same-subscription VNet, its resource group and one private management host IPv4 address. The optional plan adds reciprocal peering and allows TCP 22 from that host. The two address spaces must be disjoint and the operator must have peering rights in both networks. Review the route tables and peering charges before applying. Transfer the bundle via SSH on this private path. Review the scanner results and subscription costs before a real staging run.

On an approved host, initialize a fresh data directory and run the existing staging entry point with the bundle and the separately recorded digest.

```bash
bash scripts/staging-local.sh --approved-private-staging /absolute/bundle "$MANIFEST_SHA256"
```

The loader verifies the manifest, source revision, archive checksum, service list, image IDs and server platform. Compose starts the transferred tags with building and pulling disabled. The frontend listens on loopback and the script runs the security preflight and an authenticated smoke test.

The release workflow rehearses the same path on a disposable runner. The image vulnerability gate stays active. A green rehearsal confirms functional startup. Staging approval also requires review of high and critical findings and a subscription-specific plan, credit check and cost decision.
