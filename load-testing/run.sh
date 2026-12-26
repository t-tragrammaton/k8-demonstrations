#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCENARIO="${1:-normal}"
OUT_DIR="${ROOT_DIR}/load-testing/results"
mkdir -p "${OUT_DIR}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
k6 run --summary-export "${OUT_DIR}/${SCENARIO}-${STAMP}.json" \
  "${ROOT_DIR}/load-testing/scenarios/${SCENARIO}.js"
echo "wrote ${OUT_DIR}/${SCENARIO}-${STAMP}.json"
