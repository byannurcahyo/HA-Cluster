#!/bin/bash
# =============================================================================
# inject_failure.sh — Inject failure by stopping Patroni on the current primary
# =============================================================================
set -euo pipefail

NODE="${1:-node1}"
DOMAIN="byannurcahyo.my.id"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="${SCRIPT_DIR}/../../docs/results/failover"

mkdir -p "$LOG_DIR"

echo "============================================="
echo "  Injecting failure on ${NODE}.${DOMAIN}"
echo "============================================="

INJECT_TIME=$(date +%s)
echo "FAILURE_INJECTED: ${INJECT_TIME} NODE: ${NODE}" | tee -a "${LOG_DIR}/${NODE}_failover.log"

ssh "root@${NODE}.${DOMAIN}" "systemctl stop patroni"

echo "Patroni stopped on ${NODE}"
echo "Inject time (epoch): ${INJECT_TIME}"
echo ""
echo "Next step: run record_rto.sh ${INJECT_TIME} to monitor recovery."
