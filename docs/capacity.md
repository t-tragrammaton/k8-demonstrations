# Capacity assumptions

These requests and limits are sized for a local kind cluster on a 4 vCPU laptop or small VM. They are not production capacity numbers for a shared AKS cluster.

## Why these values

- The API is request/response and mostly waits on PostgreSQL and Redis. `50m` CPU / `96Mi` memory is enough for FastAPI plus one worker process inside the container, with headroom to `250m` / `256Mi`.
- The worker spends most of its time in a short document scan plus a configurable delay. `50m` / `96Mi` requested, `300m` / `256Mi` limited.
- PostgreSQL holds small job rows for a lab workload. `100m` / `256Mi` requested, `1Gi` volume.
- Redis holds only job ids and locks. `50m` / `64Mi` requested.
- Two API replicas allow a rolling update and a pod disruption budget of `minAvailable: 1`.
- One worker replica is enough at idle. HPA can raise it to 4 when CPU stays above 70%.

## What would change in a real environment

Measure p95 latency, queue depth, and working-set memory under expected traffic, then raise requests so the scheduler does not overcommit. Do not copy the local numbers into AKS without that measurement.
