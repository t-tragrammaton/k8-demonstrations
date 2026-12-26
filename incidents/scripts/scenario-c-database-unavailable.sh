#!/usr/bin/env bash
set -euo pipefail
API_URL="${API_URL:-http://127.0.0.1:30080}"
kubectl -n docproc scale statefulset/postgres --replicas=0
sleep 5
code="$(curl -sS -o /tmp/ready.json -w '%{http_code}' "${API_URL}/ready" || true)"
echo "ready during outage: ${code}"
test "${code}" = "503"
kubectl -n docproc scale statefulset/postgres --replicas=1
kubectl -n docproc rollout status statefulset/postgres --timeout=180s
for _ in $(seq 1 30); do
  if curl -fsS "${API_URL}/ready" >/dev/null; then
    echo "database recovery succeeded"
    exit 0
  fi
  sleep 2
done
echo "database did not recover" >&2
exit 1
