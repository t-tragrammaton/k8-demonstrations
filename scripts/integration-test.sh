#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

API_URL="${API_URL:-http://127.0.0.1:30080}"

echo "invalid request should fail"
code="$(curl -sS -o /tmp/invalid.json -w '%{http_code}' -X POST "${API_URL}/v1/jobs" \
  -H 'Content-Type: application/json' \
  -d '{"document_name":"","content":""}')"
test "${code}" = "422"

echo "duplicate idempotency key should return the same job"
first="$(curl -fsS -X POST "${API_URL}/v1/jobs" -H 'Content-Type: application/json' -H 'Idempotency-Key: k8s-dup' -d '{"document_name":"dup.txt","content":"same"}')"
second_code="$(curl -sS -o /tmp/dup.json -w '%{http_code}' -X POST "${API_URL}/v1/jobs" -H 'Content-Type: application/json' -H 'Idempotency-Key: k8s-dup' -d '{"document_name":"dup.txt","content":"same"}')"
test "${second_code}" = "200"
python3 - <<PY
import json
first = json.loads('''${first}''')
second = json.load(open("/tmp/dup.json"))
assert first["id"] == second["id"]
print("duplicate submission preserved job", first["id"])
PY

echo "missing job should 404"
code="$(curl -sS -o /dev/null -w '%{http_code}' "${API_URL}/v1/jobs/00000000-0000-0000-0000-000000000001")"
test "${code}" = "404"

echo "kubernetes integration checks passed"
