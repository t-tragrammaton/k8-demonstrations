#!/usr/bin/env bash
set -euo pipefail
API_URL="${API_URL:-http://127.0.0.1:30080}"
JOB="$(curl -fsS -X POST "${API_URL}/v1/jobs" -H 'Content-Type: application/json' -d '{"document_name":"incident-b.txt","content":"worker failure recovery"}')"
JOB_ID="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])' <<<"${JOB}")"
POD="$(kubectl -n docproc get pod -l app.kubernetes.io/component=worker -o jsonpath='{.items[0].metadata.name}')"
kubectl -n docproc delete pod "${POD}" --wait=false
for _ in $(seq 1 40); do
  STATUS="$(curl -fsS "${API_URL}/v1/jobs/${JOB_ID}")"
  if grep -q '"status":"completed"' <<<"${STATUS}"; then
    echo "${STATUS}"
    echo "job recovered after worker deletion"
    exit 0
  fi
  sleep 2
done
echo "job did not recover" >&2
exit 1
