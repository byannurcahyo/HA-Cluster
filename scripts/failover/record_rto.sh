#!/bin/bash
# =============================================================================
# record_rto.sh — Monitor Patroni for recovery and record RTO
# =============================================================================
set -euo pipefail

NODES=("node1" "node2" "node3")
DOMAIN="byannurcahyo.my.id"
PORT=8008
INJECT_TIME="${1:?Usage: $0 <inject_epoch_time>}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="${SCRIPT_DIR}/../../docs/results/failover"

mkdir -p "$LOG_DIR"

echo "============================================="
echo "  Monitoring cluster recovery..."
echo "  Inject time: ${INJECT_TIME}"
echo "============================================="

TIMEOUT=120
ELAPSED=0

while [ "$ELAPSED" -lt "$TIMEOUT" ]; do
    for node in "${NODES[@]}"; do
        STATUS=$(curl -s -o /dev/null -w "%{http_code}" \
            "http://${node}.${DOMAIN}:${PORT}/primary" 2>/dev/null || true)

        if [ "$STATUS" = "200" ]; then
            RECOVERY_TIME=$(date +%s)
            RTO=$((RECOVERY_TIME - INJECT_TIME))
            echo ""
            echo "============================================="
            echo "  Recovery detected!"
            echo "  New primary: ${node}.${DOMAIN}"
            echo "  Recovery time: ${RECOVERY_TIME}"
            echo "  RTO: ${RTO}s"
            echo "============================================="
            echo "RECOVERY_DETECTED: ${RECOVERY_TIME} NODE: ${node} RTO: ${RTO}s" \
                | tee -a "${LOG_DIR}/rto_results.log"
            exit 0
        fi
    done

    printf "."
    sleep 1
    ELAPSED=$((ELAPSED + 1))
done

echo ""
echo "ERROR: Recovery not detected within ${TIMEOUT}s timeout."
exit 1
