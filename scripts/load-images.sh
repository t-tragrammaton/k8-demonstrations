#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

require_cmd kind
kind load docker-image "${API_IMAGE}" --name "${CLUSTER_NAME}"
kind load docker-image "${WORKER_IMAGE}" --name "${CLUSTER_NAME}"
