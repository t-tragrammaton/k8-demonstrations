#!/usr/bin/env bash
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"

require_cmd kubectl
kubectl get namespace "${NAMESPACE}" >/dev/null 2>&1 || kubectl create namespace "${NAMESPACE}"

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
