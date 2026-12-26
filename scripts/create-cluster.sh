#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

require_cmd kind
require_cmd kubectl

if kind get clusters | grep -qx "${CLUSTER_NAME}"; then
  echo "cluster ${CLUSTER_NAME} already exists"
else
  kind create cluster --config "${ROOT_DIR}/kind/cluster.yaml"
fi

kubectl cluster-info --context "kind-${CLUSTER_NAME}"
