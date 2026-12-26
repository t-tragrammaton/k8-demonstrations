#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

require_cmd helm
require_cmd kubectl

"${ROOT_DIR}/scripts/create-secrets.sh"

helm upgrade --install "${RELEASE}" "${ROOT_DIR}/helm/platform" \
  --namespace "${NAMESPACE}" \
  -f "${ROOT_DIR}/helm/platform/values-local.yaml" \
  --wait \
  --timeout 5m

if kubectl -n "${NAMESPACE}" get job docproc-migrate >/dev/null 2>&1; then
  kubectl -n "${NAMESPACE}" wait --for=condition=complete job/docproc-migrate --timeout=180s
fi
kubectl -n "${NAMESPACE}" rollout status statefulset/postgres --timeout=180s
kubectl -n "${NAMESPACE}" rollout status statefulset/redis --timeout=180s
kubectl -n "${NAMESPACE}" rollout status deployment/docproc-api --timeout=180s
kubectl -n "${NAMESPACE}" rollout status deployment/docproc-worker --timeout=180s
