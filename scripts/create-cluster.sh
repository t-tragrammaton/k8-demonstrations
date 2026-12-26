#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

require_cmd kind
require_cmd kubectl
require_cmd curl

CALICO_VERSION="${CALICO_VERSION:-v3.29.3}"
CALICO_MANIFEST="https://raw.githubusercontent.com/projectcalico/calico/${CALICO_VERSION}/manifests/calico.yaml"

if kind get clusters | grep -qx "${CLUSTER_NAME}"; then
  echo "cluster ${CLUSTER_NAME} already exists"
else
  kind create cluster --config "${ROOT_DIR}/kind/cluster.yaml"
fi

if ! kubectl -n kube-system get daemonset calico-node >/dev/null 2>&1; then
  kubectl apply -f "${CALICO_MANIFEST}"
fi

# Nested kernels in this lab reject ipset; Calico nftables mode enforces NetworkPolicy without it.
kubectl -n kube-system set env daemonset/calico-node FELIX_NFTABLESMODE=Enabled
kubectl -n kube-system rollout status daemonset/calico-node --timeout=180s
kubectl -n kube-system rollout status deployment/calico-kube-controllers --timeout=180s

# kube-proxy iptables mode needs xt_statistic, which this kernel does not provide.
kubectl -n kube-system get configmap kube-proxy -o yaml \
  | sed 's/mode: iptables/mode: nftables/' \
  | kubectl apply -f -
kubectl -n kube-system rollout restart daemonset/kube-proxy
kubectl -n kube-system rollout status daemonset/kube-proxy --timeout=180s

kubectl wait --for=condition=Ready node --all --timeout=180s
kubectl cluster-info --context "kind-${CLUSTER_NAME}"
