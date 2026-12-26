#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

require_cmd kubectl
if ! kubectl get namespace "${NAMESPACE}" >/dev/null 2>&1; then
  kubectl create namespace "${NAMESPACE}"
fi
kubectl label namespace "${NAMESPACE}" \
  app.kubernetes.io/managed-by=Helm \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/audit=restricted \
  pod-security.kubernetes.io/warn=restricted \
  --overwrite
kubectl annotate namespace "${NAMESPACE}" \
  meta.helm.sh/release-name="${RELEASE}" \
  meta.helm.sh/release-namespace="${NAMESPACE}" \
  --overwrite

if kubectl -n "${NAMESPACE}" get secret docproc-secrets >/dev/null 2>&1; then
  echo "secret docproc-secrets already exists"
  exit 0
fi

POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-$(openssl rand -hex 16)}"
kubectl -n "${NAMESPACE}" create secret generic docproc-secrets \
  --from-literal=POSTGRES_PASSWORD="${POSTGRES_PASSWORD}" \
  --from-literal=DATABASE_URL="postgresql+asyncpg://docproc:${POSTGRES_PASSWORD}@postgres:5432/docproc" \
  --from-literal=DATABASE_URL_SYNC="postgresql+psycopg://docproc:${POSTGRES_PASSWORD}@postgres:5432/docproc" \
  --from-literal=REDIS_URL="redis://redis:6379/0"
echo "created secret docproc-secrets"
