#!/usr/bin/env bash
set -euo pipefail
API_URL="${API_URL:-http://127.0.0.1:30080}"
POD="$(kubectl -n docproc get pod -l app.kubernetes.io/component=api -o jsonpath='{.items[0].metadata.name}')"
echo "deleting ${POD}"
kubectl -n docproc delete pod "${POD}" --wait=false
for _ in $(seq 1 30); do
  if curl -fsS "${API_URL}/ready" >/dev/null; then
    kubectl -n docproc get pods -l app.kubernetes.io/component=api
    echo "API recovered"
    exit 0
  fi
  sleep 2
done
echo "API did not recover" >&2
exit 1
