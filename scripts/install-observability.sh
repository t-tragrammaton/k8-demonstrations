#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

require_cmd helm
require_cmd kubectl

helm repo add prometheus-community https://prometheus-community.github.io/helm-charts >/dev/null
helm repo update >/dev/null

helm upgrade --install kube-prometheus prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace \
  -f "${ROOT_DIR}/monitoring/prometheus/values.yaml" \
  --wait \
  --timeout 8m

kubectl -n monitoring apply -f "${ROOT_DIR}/monitoring/alerts/docproc-rules.yaml"
kubectl -n monitoring create configmap docproc-grafana-dashboard \
  --from-file="${ROOT_DIR}/monitoring/grafana/dashboards/docproc.json" \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl -n monitoring label configmap docproc-grafana-dashboard grafana_dashboard=1 --overwrite
