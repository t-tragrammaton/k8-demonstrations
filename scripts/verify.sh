#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

require_cmd kubectl
require_cmd curl

kubectl -n "${NAMESPACE}" get pods,svc,hpa,pdb,networkpolicy
kubectl -n "${NAMESPACE}" wait --for=condition=ready pod -l app.kubernetes.io/component=api --timeout=180s
kubectl -n "${NAMESPACE}" wait --for=condition=ready pod -l app.kubernetes.io/component=worker --timeout=180s

API_URL="${API_URL:-http://127.0.0.1:30080}"
curl -fsS "${API_URL}/health"
echo
curl -fsS "${API_URL}/ready"
echo

JOB_JSON="$(curl -fsS -X POST "${API_URL}/v1/jobs" \
  -H 'Content-Type: application/json' \
  -d '{"document_name":"verify.txt","content":"kind verification job"}')"
echo "${JOB_JSON}"
JOB_ID="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])' <<<"${JOB_JSON}")"

for _ in $(seq 1 30); do
  STATUS="$(curl -fsS "${API_URL}/v1/jobs/${JOB_ID}")"
  echo "${STATUS}"
  if grep -q '"status":"completed"' <<<"${STATUS}"; then
    echo "verification succeeded"
    exit 0
  fi
  sleep 2
done

echo "job ${JOB_ID} did not complete" >&2
exit 1
