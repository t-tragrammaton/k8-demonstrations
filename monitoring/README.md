# Observability

Prometheus scrapes API pods on `:8000/metrics` and worker pods on `:9101/metrics`. Grafana loads `dashboards/docproc.json`.

## Metrics

| Metric | Meaning | If it looks wrong |
| --- | --- | --- |
| `docproc_api_requests_total` | Request count by method, route, and status | A sudden 5xx increase usually means dependency failure or a bad rollout |
| `docproc_api_request_duration_seconds` | API latency histogram | High p95 with low CPU often means PostgreSQL or Redis latency |
| `docproc_jobs_submitted_total` | Accepted jobs | A drop with healthy HTTP means clients stopped submitting |
| `docproc_worker_jobs_processed_total` | Terminal worker outcomes | Compare `completed`, `retried`, `failed`, and `dead_lettered` |
| `docproc_worker_job_duration_seconds` | Processing time | Rising duration with a growing queue means the worker is the bottleneck |
| `docproc_worker_job_failures_total` | Failures by kind | `malformed` is a producer bug; `transient` is retry pressure |
| `docproc_queue_depth` | Jobs waiting in Redis | Sustained growth means workers are down or too slow |
| `docproc_worker_up` | Worker consume loop is running | `0` means the process is shutting down or crashed |
| CPU / memory / replica metrics | From metrics-server and kube-state-metrics | Use these with HPA events during load tests |

Labels stay low-cardinality. Job IDs and request IDs are not metric labels.

## Local access

- Prometheus: `http://127.0.0.1:30090`
- Grafana: `http://127.0.0.1:30030` with user `admin` and the local password in `prometheus/values.yaml`
