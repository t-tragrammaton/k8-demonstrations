#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

require_cmd kubectl
kubectl create namespace argocd >/dev/null 2>&1 || true
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/v2.13.3/manifests/install.yaml
kubectl -n argocd rollout status deployment/argocd-server --timeout=300s
kubectl apply -f "${ROOT_DIR}/gitops/applications/docproc-local.yaml"
echo "Argo CD installed. Port-forward with: kubectl -n argocd port-forward svc/argocd-server 8080:443"
