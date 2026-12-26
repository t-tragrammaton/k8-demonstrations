# Kubernetes Production Operations Platform

A small document-processing platform used to practice deploying, operating, monitoring, scaling, and recovering a containerized service.

The application has three parts:

- **API**: FastAPI service that accepts jobs, validates input, and exposes `/health`, `/ready`, `/metrics`, and OpenAPI docs.
- **Worker**: asynchronous processor that pulls job ids from Redis, writes results to PostgreSQL, retries transient failures, and shuts down cleanly.
- **Data layer**: PostgreSQL for durable job records and Redis for the queue and short-lived locks.

## Current status

| Phase | Scope | Status |
| --- | --- | --- |
| 1. Foundation | App, tests, Dockerfiles, Compose | Implemented in this revision |
| 2. Kubernetes | kind, Helm, probes, policies | Not started |
| 3. Observability | Prometheus, Grafana, alerts | Application metrics only |
| 4. CI/CD | GitHub Actions, scans, SBOM | Not started |
| 5. GitOps | Argo CD | Not started |
| 6. Reliability | Incidents, k6, autoscaling | Not started |
| 7. Cloud | Optional Azure AKS | Not started |

This repository does not claim a Kubernetes or cloud deployment yet.

## Architecture

See [docs/architecture.md](docs/architecture.md) and the ADRs in [docs/adr](docs/adr).

```text
Client -> API -> PostgreSQL
              -> Redis queue -> Worker -> PostgreSQL
```

## Prerequisites

- Python 3.12
- Docker and Docker Compose, for the container path
- PostgreSQL 16 and Redis 7, for the host-process test path

## Local application setup

```bash
cp .env.example .env
make install
make migrate
make test
```

Run the API and worker in separate terminals:

```bash
set -a && source .env && set +a
export PYTHONPATH=app/common/src:app/api/src:app/worker/src
.venv/bin/uvicorn docproc_api.main:app --host 127.0.0.1 --port 8000
```

```bash
set -a && source .env && set +a
export PYTHONPATH=app/common/src:app/worker/src
.venv/bin/python -m docproc_worker.main
```

Submit a job:

```bash
curl -sS -X POST http://127.0.0.1:8000/v1/jobs \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-1' \
  -d '{"document_name":"notes.txt","content":"hello platform"}'
```

OpenAPI docs are at `http://127.0.0.1:8000/docs`. Worker metrics are exposed on port `9101` when the worker runs in Compose.

## Docker Compose

```bash
make compose-up
curl -sS http://127.0.0.1:8000/ready
make compose-down
```

Compose uses local-only default credentials from `.env.example`. Those values are for laptop demos, not shared environments.

## Image trade-offs

The API and worker use separate images from the same slim Python base. Multi-stage builds keep compilers out of the runtime image. The runtime user is UID 10001. Dependencies are pinned. Secrets are injected at runtime.

The slim Debian image is larger than distroless or Alpine, but it avoids musl wheel issues and keeps health checks and debugging simpler. Distroless would shrink the attack surface further and is a reasonable later hardening step.

## Testing

```bash
make test-unit
make test-integration
```

Integration tests expect local PostgreSQL and Redis. Stop the Compose API and worker first if those containers are publishing the same ports, otherwise the Compose worker will consume test jobs. The tests cover invalid requests, duplicate submissions, worker retries, malformed queue messages, dependency failures, stale-job recovery, and graceful shutdown.

## Known limitations

- Kubernetes, Helm, Terraform, Argo CD, GitHub Actions, Grafana, k6, and incident drills are not in this revision.
- Document content is stored in PostgreSQL and capped by `MAX_DOCUMENT_BYTES`.
- Redis is a single instance with no Sentinel or Cluster configuration.
- There is no authentication on the API. That is acceptable only for a local operations lab.
- Compose credentials are default local values and must be replaced before any shared deployment.

## Later phases

The remaining platform work will add kind, Helm, metrics-server, Prometheus, Grafana, CI, GitOps, load tests, and an optional Azure path. Those pieces will be added only after they can be run and verified.
