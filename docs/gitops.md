# GitOps

CI builds and scans an image. CD deploys a Git revision. A green image build does not change the cluster until Git desired state changes and Argo CD syncs it.

## Install

```bash
./scripts/install-argocd.sh
```

`install-argocd.sh` applies the Application, waits for the `docproc` namespace, then creates `docproc-secrets`.

The Application in `gitops/applications/docproc-local.yaml` tracks `helm/platform` on `main` with automated sync, self-heal, and prune.

Use either the Helm scripts or Argo CD as the owner of the `docproc` release. If both are active, Argo CD reports the Helm-managed objects as shared resources. To hand the namespace to Argo CD:

```bash
helm uninstall docproc -n docproc
kubectl -n argocd annotate application docproc-local argocd.argoproj.io/refresh=hard --overwrite
```

Leave `docproc-secrets` in place. The chart does not create that Secret.

## How a commit changes the cluster

1. Change `helm/platform/values-local.yaml`, for example `api.replicaCount`.
2. Commit and push to `main`.
3. Argo CD detects drift and syncs.
4. Confirm with `kubectl -n docproc get deploy docproc-api`.

## Rollback

```bash
git revert <bad-commit>
git push origin main
```

Argo CD syncs the reverted desired state. For an emergency cluster rollback that is not yet in Git:

```bash
argocd app rollback docproc-local <history-id>
```

Then put the same change back into Git so self-heal does not undo the rollback.

## Prune

Prune deletes cluster objects that were removed from Git. It does not delete the namespace or the externally created `docproc-secrets` Secret.
