#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

require_cmd kubectl
require_cmd curl

kubectl -n "${NAMESPACE}" get pods,svc,hpa,pdb,networkpolicy
kubectl -n "${NAMESPACE}" wait --for=condition=ready pod -l app.kubernetes.io/component=api --timeout=180s
kubectl -n "${NAMESPACE}" wait --for=condition=ready pod -l app.kubernetes.io/component=worker --timeout=180s
kubectl -n kube-system get daemonset calico-node

kubectl -n "${NAMESPACE}" delete pod netpol-check --ignore-not-found --wait=true >/dev/null
kubectl -n "${NAMESPACE}" run netpol-check --restart=Never --image=busybox:1.36.1 \
  --overrides='{"spec":{"securityContext":{"runAsNonRoot":true,"runAsUser":65534,"seccompProfile":{"type":"RuntimeDefault"}},"containers":[{"name":"netpol-check","image":"busybox:1.36.1","command":["nc","-z","-w","3","postgres","5432"],"securityContext":{"allowPrivilegeEscalation":false,"readOnlyRootFilesystem":true,"runAsNonRoot":true,"runAsUser":65534,"capabilities":{"drop":["ALL"]}}}]}}' \
  --command -- nc -z -w 3 postgres 5432 >/dev/null
for _ in $(seq 1 30); do
  PHASE="$(kubectl -n "${NAMESPACE}" get pod netpol-check -o jsonpath='{.status.phase}' 2>/dev/null || true)"
  if [[ "${PHASE}" == "Succeeded" || "${PHASE}" == "Failed" ]]; then
    break
  fi
  sleep 2
done
kubectl -n "${NAMESPACE}" delete pod netpol-check --ignore-not-found --wait=true >/dev/null
if [[ "${PHASE}" == "Succeeded" ]]; then
  echo "NetworkPolicy failed: an unlabeled pod reached PostgreSQL" >&2
  exit 1
fi
if [[ "${PHASE}" != "Failed" ]]; then
  echo "NetworkPolicy check pod did not finish" >&2
  exit 1
fi
echo "NetworkPolicy blocked an unlabeled pod from PostgreSQL"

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
