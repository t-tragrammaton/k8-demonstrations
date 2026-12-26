# GitOps

CI builds and scans an image. CD deploys a Git revision. A green image build does not change the cluster until Git desired state changes and Argo CD syncs it.

## Install

```bash
./scripts/install-argocd.sh
```

`install-argocd.sh` applies the Application, waits for the `docproc` namespace, then creates `docproc-secrets`.

The Application in `gitops/applications/docproc-local.yaml` tracks `helm/platform` on `main` with automated sync, self-heal, and prune. When an HPA is enabled, the Deployment omits `spec.replicas`, and the Application ignores replica drift so self-heal does not undo HPA scaling.

Use either the Helm scripts or Argo CD as the owner of the `docproc` release. If both are active, Argo CD reports the Helm-managed objects as shared resources. To hand the namespace to Argo CD:

```bash
helm uninstall docproc -n docproc
kubectl -n argocd annotate application docproc-local argocd.argoproj.io/refresh=hard --overwrite
```

Leave `docproc-secrets` in place. The chart does not create that Secret.

## How an application commit changes the cluster

For application changes, the publish workflow automates the image promotion:

1. Push an application change to `main`.
2. CI runs tests, Helm/Terraform validation, image builds, and security scans.
3. Only after CI succeeds, the publish workflow builds and pushes API and worker images tagged with the exact tested commit SHA.
4. The workflow updates `helm/platform/values-local.yaml` with the GHCR image repositories and immutable SHA tag, then commits that desired state to `main`.
5. Argo CD detects the Helm values change and syncs the new image references.
6. The publish workflow dispatches CI on the GitOps commit. That run does not publish images again.
7. Confirm with `kubectl -n docproc get deploy docproc-api` and `kubectl -n docproc rollout status deploy/docproc-api`.

The workflow skips a stale run if `main` has advanced beyond the commit it tested. Changes to deployment configuration, such as replica counts or resource limits, can still be edited directly in the Helm values and pushed; Argo CD syncs those changes too.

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
