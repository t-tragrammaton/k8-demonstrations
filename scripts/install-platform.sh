#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

require_cmd helm
require_cmd kubectl

"${ROOT_DIR}/scripts/create-secrets.sh"

helm upgrade --install "${RELEASE}" "${ROOT_DIR}/helm/platform" \
  --namespace "${NAMESPACE}" \
  --create-namespace \
  -f "${ROOT_DIR}/helm/platform/values-local.yaml" \
  --wait \
  --timeout 5m

kubectl -n "${NAMESPACE}" wait --for=condition=complete job/docproc-migrate --timeout=180s || true
kubectl -n "${NAMESPACE}" rollout status deployment/docproc-api --timeout=180s
kubectl -n "${NAMESPACE}" rollout status deployment/docproc-worker --timeout=180s
