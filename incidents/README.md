# Incident simulations

These are lab exercises, not real production incidents.

| Scenario | Script | What it proves |
| --- | --- | --- |
| A. API pod failure | `scripts/scenario-a-api-pod-failure.sh` | Kubernetes replaces a killed API pod and the Service stays reachable |
| B. Worker failure | `scripts/scenario-b-worker-failure.sh` | A killed worker does not lose a queued job |
| C. Database unavailable | `scripts/scenario-c-database-unavailable.sh` | `/ready` fails and recovers after PostgreSQL returns |
| D. Traffic spike | `scripts/scenario-d-traffic-spike.sh` | Load and replica counts are recorded from a real run |

Run them only against the local kind cluster.
