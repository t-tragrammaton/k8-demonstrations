# Kubernetes Production Operations Platform

A document-processing platform for deploying, operating, monitoring, scaling, and recovering a containerized service on Kubernetes.

The application has three parts:

- **API**: FastAPI service that accepts jobs, validates input, and exposes `/health`, `/ready`, `/metrics`, and OpenAPI docs.
- **Worker**: asynchronous processor that pulls job ids from Redis, writes results to PostgreSQL, retries transient failures, and shuts down cleanly.
- **Data layer**: PostgreSQL StatefulSet for durable job records and Redis StatefulSet for the queue, locks, and append-only persistence.

## Architecture

See [docs/architecture.md](docs/architecture.md), [docs/capacity.md](docs/capacity.md), [docs/verification.md](docs/verification.md), and the ADRs in [docs/adr](docs/adr).

```text
Client -> API -> PostgreSQL
              -> Redis queue -> Worker -> PostgreSQL
                     ^
                     |
              Prometheus / Grafana
```

Local Kubernetes uses kind with Calico, so the Helm NetworkPolicies are enforced. The API, worker, PostgreSQL, and Redis run in the `docproc` namespace with restricted Pod Security, non-root containers, probes, HPAs, and PodDisruptionBudgets.

## Prerequisites

- Docker
- kubectl, Helm, kind
- Python 3.12 for host tests
- k6 for load tests

## Local Compose path

```bash
make compose-up
curl -sS http://127.0.0.1:8000/ready
make compose-down
```

## Local Kubernetes path

```bash
./scripts/up.sh
./scripts/integration-test.sh
```

That sequence builds images, creates the kind cluster, installs Calico, loads images, installs metrics-server, installs the Helm release, installs Prometheus and Grafana, and submits a verification job.

Useful endpoints after `up.sh`:

- API: `http://127.0.0.1:30080`
- Prometheus: `http://127.0.0.1:30090`
- Grafana: `http://127.0.0.1:30030`

Tear down with `./scripts/teardown.sh`.

## Individual scripts

1. `./scripts/build-images.sh`
2. `./scripts/create-cluster.sh`
3. `./scripts/load-images.sh`
4. `./scripts/install-platform.sh`
5. `./scripts/verify.sh`
6. `./scripts/integration-test.sh`
7. `./scripts/teardown.sh`

## Terraform

Local clusters are created with kind. Azure AKS is provisioned from `infrastructure/terraform`. See [infrastructure/terraform/README.md](infrastructure/terraform/README.md).

## GitOps

See [docs/gitops.md](docs/gitops.md). CI builds an image. CD deploys a Git revision through Argo CD. The Application in `gitops/applications/docproc-local.yaml` tracks this repository on `main`.

## CI/CD

`.github/workflows/ci.yaml` runs lint, tests, Helm validation, Terraform validation, image builds, Trivy scans, and SBOM generation. Critical or high findings fail the job. `.github/workflows/publish.yaml` runs only after the `ci` workflow succeeds for a push to `main`, checks out the exact tested commit, and publishes immutable commit-SHA image tags to GHCR. It then updates `helm/platform/values-local.yaml` with those image references and commits the desired state for Argo CD to sync. A stale-run guard prevents an older workflow from rolling `main` back to an earlier image. The update is pushed with `GITHUB_TOKEN`, so it does not start another push workflow. After that commit, the publish workflow dispatches `ci` on `main` so the GitOps commit still gets check results. Publish ignores `workflow_dispatch`, which keeps the image update from looping.

## Monitoring

See [monitoring/README.md](monitoring/README.md).

## Load testing

```bash
./load-testing/run.sh normal
./load-testing/run.sh spike
```

Reports are written to `load-testing/results/` from the k6 run.

## Incident simulations

See [incidents/README.md](incidents/README.md).

## Troubleshooting

- If NodePort `30080` does not answer, check `kubectl -n docproc get pods` and kind port mappings.
- If `/ready` is 503, check PostgreSQL and Redis pods and the `docproc-secrets` Secret.
- If HPA shows `<unknown>`, wait for metrics-server.
- If integration tests on the host race Compose, stop the Compose API and worker first.

## Security

- Images run as non-root.
- Kubernetes secrets are created by script and stay out of Git.
- NetworkPolicies default-deny traffic inside `docproc`. Calico enforces those policies on the kind cluster.
- The API is unauthenticated and is meant for this lab cluster.
- Grafana's local password is a lab default. Change it on any shared cluster.
