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

## CI to GitOps

These results are from the GitHub Actions run on 25 Dec 2026, around 11:10–11:17 PM CT.

- CI run [51901193066](https://github.com/t-tragrammaton/k8-demonstrations/actions/runs/51901193066) succeeded for `04c109ba3b499d989614342512c403be47a02377`. Python, Helm, Terraform, image scans, and the IaC scan all passed.
- Publish run [51901299224](https://github.com/t-tragrammaton/k8-demonstrations/actions/runs/51901299224) succeeded after that CI run.
- GHCR accepted `ghcr.io/t-tragrammaton/k8-demonstrations/docproc-api:04c109ba3b499d989614342512c403be47a02377` and `ghcr.io/t-tragrammaton/k8-demonstrations/docproc-worker:04c109ba3b499d989614342512c403be47a02377`. Both tags were pulled anonymously.
- The publish workflow committed `e6ec06bac9d5bee23feee382b1604bb0bbd3978c` (`chore(gitops): deploy 04c109ba3b49`) and updated `helm/platform/values-local.yaml` to those image repositories, the commit SHA tag, and `imagePullPolicy: Always`.
- That GitOps commit did not start another push workflow.
- Argo CD synced `docproc-local` to `e6ec06b`. The Application reported `Synced` and `Healthy`.
- API and worker pods ran the GHCR images above. API digest `sha256:c59c435641b99e7b85b889448a279365c54b0a93a2e9e34cf0dc3719f8c408bb`. Worker digest `sha256:176ccaca648202e6ef6b36849339f90931f21e1cd596264598c46fb40918ac9e`.
- The PostSync migrate pod `docproc-migrate-9gkz7` reached `Succeeded`.
- `/ready` returned 200, and job `383285c0-146b-4dd6-ab31-4f10e14d26f7` reached `completed`.

## HPA and GitOps recheck

These results are from 26 Dec 2026, around 8:10–8:20 AM CT. Before the fix, Argo CD self-heal reset the API Deployment to the Helm replica count while the HPA scaled it, the Application went `OutOfSync`, and probes timed out during the replica fight.

- CI run [51959189898](https://github.com/t-tragrammaton/k8-demonstrations/actions/runs/51959189898) succeeded for `6a448f3c93af238717529daf76904a2dbd82ad1f`. Python, Helm, Terraform, image scans, and the IaC scan all passed.
- Publish run [51959313191](https://github.com/t-tragrammaton/k8-demonstrations/actions/runs/51959313191) succeeded, pushed the commit-SHA images, and committed `988c515c4ce98bcaf2202c04181e2d8ad126bad1` (`chore(gitops): deploy 6a448f3c93af`).
- The publish workflow then dispatched CI run [51959409824](https://github.com/t-tragrammaton/k8-demonstrations/actions/runs/51959409824) on `988c515`. That run succeeded. No publish run was created for the GitOps commit.
- GHCR tags `ghcr.io/t-tragrammaton/k8-demonstrations/docproc-api:6a448f3c93af238717529daf76904a2dbd82ad1f` and `ghcr.io/t-tragrammaton/k8-demonstrations/docproc-worker:6a448f3c93af238717529daf76904a2dbd82ad1f` were pulled. API digest `sha256:08312a5d474d4ba9b75ae36d37406b1ec8fb828c791f804de8a231eac85682a4`. Worker digest `sha256:108c342bc8518c9843b71633642602c3d7a65043cf432e6eb64ed77b01cb7014`.
- Argo CD synced `docproc-local` to `988c515` and reported `Synced` and `Healthy` while the API Deployment stayed at 3 replicas and the HPA reported `AbleToScale=True` and `ScalingActive=True`.
- The PostSync migrate job completed. `/ready`, Prometheus, and Grafana returned 200. Job `d5abe4e5-394c-41c4-bd48-e8defe143144` reached `completed`.

## Other checks

- 11 unit tests passed
- 17 integration tests passed
- Helm lint passed
- Terraform validate passed for the Azure environment
