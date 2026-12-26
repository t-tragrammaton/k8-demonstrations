# Kubernetes Production Operations Platform

A document-processing platform used to deploy, operate, monitor, scale, and recover a containerized service on Kubernetes.

The application has three parts:

- **API**: FastAPI service that accepts jobs, validates input, and exposes `/health`, `/ready`, `/metrics`, and OpenAPI docs.
- **Worker**: asynchronous processor that pulls job ids from Redis, writes results to PostgreSQL, retries transient failures, and shuts down cleanly.
- **Data layer**: PostgreSQL for durable job records and Redis for the queue and short-lived locks.

## Current status

| Area | Status |
| --- | --- |
| Application, tests, Docker, Compose | Implemented and previously verified |
| kind + Helm platform | Implemented; see verification notes from the latest local run |
| Prometheus, Grafana, alerts | Implemented as installable manifests |
| GitHub Actions | Implemented; runs after this repository is on GitHub |
| Argo CD manifests | Implemented; requires a cluster and the Git remote |
| Incident scripts and k6 scenarios | Implemented |
| Azure AKS Terraform | Code only. Not applied |

This is a local operations lab. It is not a claim that a production cloud cluster has been stood up.

## Architecture

See [docs/architecture.md](docs/architecture.md), [docs/capacity.md](docs/capacity.md), and the ADRs in [docs/adr](docs/adr).

```text
Client -> API -> PostgreSQL
              -> Redis queue -> Worker -> PostgreSQL
                     ^
                     |
              Prometheus / Grafana
```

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

That sequence builds images, creates the kind cluster, loads images, installs metrics-server, installs the Helm release, installs Prometheus and Grafana, and submits a verification job.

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

Local kind does not use Terraform. The optional Azure path lives in `infrastructure/terraform` and has not been applied. See [infrastructure/terraform/README.md](infrastructure/terraform/README.md).

## GitOps

See [docs/gitops.md](docs/gitops.md). CI builds an image. CD deploys a Git revision through Argo CD.

## CI/CD

`.github/workflows/ci.yaml` runs lint, tests, Helm validation, Terraform validation, image builds, Trivy scans, and SBOM generation. Critical or high findings fail the job. `.github/workflows/publish.yaml` publishes immutable `GITHUB_SHA` tags to GHCR.

## Monitoring

See [monitoring/README.md](monitoring/README.md).

## Load testing

```bash
./load-testing/run.sh normal
./load-testing/run.sh spike
```

Reports belong in `load-testing/results/` and must come from real runs.

## Incident simulations

See [incidents/README.md](incidents/README.md). These are lab exercises.

## Troubleshooting

- If NodePort `30080` does not answer, check `kubectl -n docproc get pods` and kind port mappings.
- If `/ready` is 503, check PostgreSQL and Redis pods and the `docproc-secrets` Secret.
- If HPA shows `<unknown>`, wait for metrics-server.
- If integration tests on the host race Compose, stop the Compose API and worker first.

## Security considerations

- Images run as non-root.
- Kubernetes secrets are created by script and are not committed.
- NetworkPolicies default-deny traffic inside `docproc`. kind's default CNI does not enforce NetworkPolicy; the objects are still the desired policy.
- The API has no authentication. That is acceptable only for this lab.
- Grafana's local password is a lab default and must be changed anywhere shared.

## Known limitations

- Azure AKS has not been deployed.
- Redis and PostgreSQL are single-instance lab deployments.
- NetworkPolicy enforcement needs a policy-capable CNI.
- Document bodies are stored in PostgreSQL and size-capped.
- Argo CD sync from Git requires the Application to point at a reachable remote.
