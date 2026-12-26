#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CLUSTER_NAME="${CLUSTER_NAME:-docproc}"
NAMESPACE="${NAMESPACE:-docproc}"
RELEASE="${RELEASE:-docproc}"
API_IMAGE="${API_IMAGE:-docproc-api:local}"
WORKER_IMAGE="${WORKER_IMAGE:-docproc-worker:local}"

require_cmd() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "missing required command: $1" >&2
    exit 1
  }
}
