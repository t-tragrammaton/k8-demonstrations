#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

require_cmd docker
docker build -f "${ROOT_DIR}/app/api/Dockerfile" -t "${API_IMAGE}" "${ROOT_DIR}"
docker build -f "${ROOT_DIR}/app/worker/Dockerfile" -t "${WORKER_IMAGE}" "${ROOT_DIR}"
echo "built ${API_IMAGE} and ${WORKER_IMAGE}"
