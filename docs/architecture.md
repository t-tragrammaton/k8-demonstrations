# Architecture

## Purpose

This platform accepts document-processing jobs over HTTP, stores durable job state in PostgreSQL, and processes work asynchronously with a Redis-backed worker. The application is intentionally small: one API, one worker, and two data stores.

## Runtime flow

```text
Client
  |
  v
API (FastAPI)
  |-- writes job row ----------------> PostgreSQL
  |-- enqueues job id ---------------> Redis list
  |
Worker
  |-- BRPOP job id <------------------ Redis list
  |-- claims job with row lock ------> PostgreSQL
  |-- writes result or retry state --> PostgreSQL
```

PostgreSQL is the source of truth. Redis is the work queue and short-lived coordination store for locks and in-flight markers.

## Job lifecycle

1. The API validates the request and inserts a `queued` job.
2. The API enqueues the job id. If enqueue fails, the job is marked `failed` and the client receives HTTP 503.
3. A worker claims the job, increments `attempts`, and sets `processing`.
4. Success writes `completed` and a JSON result.
5. Transient failure requeues the job until `max_attempts`, then marks `dead_lettered`.
6. Permanent failure marks `failed` without retry.
7. If a worker dies, `locked_until` expires and another worker requeues the stale job.

Duplicate processing is reduced with three controls: an optional `Idempotency-Key` on submit, a Redis lock per job id, and a terminal-state check before writing results.

## Health model

- `/health` reports process liveness only.
- `/ready` checks PostgreSQL and Redis and returns 503 when either dependency is unavailable.
- `/metrics` exposes Prometheus text metrics with low-cardinality labels.

## Kubernetes runtime

The local cluster is kind with Calico. Helm installs the API Deployment, worker Deployment, PostgreSQL StatefulSet, and Redis StatefulSet into `docproc`. A migrate Job runs Alembic before the API becomes ready. NetworkPolicies default-deny the namespace and allow only the API, worker, and migrate paths to PostgreSQL and Redis, plus DNS and metrics scrapes.

Prometheus scrapes API metrics on port 8000 and worker metrics on port 9101. Grafana loads the dashboard in `monitoring/grafana/dashboards`. HorizontalPodAutoscalers scale the API and worker from CPU metrics provided by metrics-server.

PostgreSQL is the source of truth and keeps a persistent volume. Redis uses a StatefulSet with append-only persistence so a pod restart does not drop the queue. Document bodies stay in PostgreSQL and are size-capped by `MAX_DOCUMENT_BYTES`.
