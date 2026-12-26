#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
kubectl -n docproc get hpa
"${ROOT_DIR}/load-testing/run.sh" spike
kubectl -n docproc get hpa,deploy
