# Local verification

These results are from a kind cluster on 25 Dec 2026, around 8:40–8:50 PM CT.

## Cluster

- kind `docproc` with Kubernetes v1.31.2
- Calico v3.29.3 in nftables mode
- kube-proxy in nftables mode
- Helm release `docproc` in namespace `docproc`

## Platform checks

- API `/health` and `/ready` returned 200 on NodePort 30080
- Verification job `41f6d4de-02b6-4ef7-b36c-03e6ba8d5b31` reached `completed`
- Integration checks passed: invalid payload 422, idempotent submit, missing job 404
- An unlabeled pod was blocked from PostgreSQL by NetworkPolicy
- HPA reported live CPU: API `16%/70%`, worker `6%/70%` at idle

## Observability

- Prometheus `/-/ready` returned 200 on NodePort 30090
- Grafana login returned 200 on NodePort 30030
- Scrape targets `docproc-api` and `docproc-worker` were `up`

## Incidents

- A: deleted API pod recovered and `/ready` returned
- B: job completed after the worker pod was deleted
- C: `/ready` returned 503 while PostgreSQL was scaled to 0, then recovered
- D: spike load scaled the API HPA to 6 replicas and the worker HPA to 3 replicas

## Load

| Scenario | Requests | Failed | p95 |
| --- | --- | --- | --- |
| normal, 5 VUs, 30s | 348 | 0 | 699 ms |
| spike, up to 40 VUs, 50s | 453 | 0 | 5.91 s |

## GitOps

Argo CD v2.13.3 synced `docproc-local` to `04c708b` on `main`. After the namespace Secret was created, the Application reported `Synced` and `Healthy`, and `/ready` returned 200.

## Other checks

- 11 unit tests passed
- Helm lint passed
- Terraform validate passed for the Azure environment
