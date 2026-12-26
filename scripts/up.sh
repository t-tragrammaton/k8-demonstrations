#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

"${ROOT_DIR}/scripts/build-images.sh"
"${ROOT_DIR}/scripts/create-cluster.sh"
"${ROOT_DIR}/scripts/load-images.sh"
"${ROOT_DIR}/scripts/install-metrics-server.sh"
"${ROOT_DIR}/scripts/install-platform.sh"
"${ROOT_DIR}/scripts/install-observability.sh"
"${ROOT_DIR}/scripts/verify.sh"
