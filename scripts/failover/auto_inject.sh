#!/bin/bash
set -euo pipefail

INJECT_AT_MIN="${1:-20}"
TARGET_NODE="${2:-auto}"
TOPOLOGY="${3:-ms-ring}"
VUS="${4:-1000}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="${SCRIPT_DIR}/../../docs/results/failover"
DOMAIN="byannurcahyo.my.id"
PORT=8008
NODES=("node1" "node2" "node3")

INJECT_AT_SEC=$((INJECT_AT_MIN * 60))

mkdir -p "$LOG_DIR"
FAILOVER_LOG="${LOG_DIR}/${TOPOLOGY}_failover.log"

echo "============================================="
echo "  Auto-Inject Failure Scheduler"
echo "============================================="
echo "  Target node : ${TARGET_NODE}"
echo "  Inject at   : t=${INJECT_AT_MIN}m (${INJECT_AT_SEC}s)"
echo "============================================="

sleep "${INJECT_AT_SEC}"

if [[ "$TARGET_NODE" == "auto" ]]; then
    echo ""
    echo "[AUTO-INJECT] Detecting current primary..."
    DETECTED=""
    for node in "${NODES[@]}"; do
        STATUS=$(curl -s -o /dev/null -w "%{http_code}" \
            "http://${node}.${DOMAIN}:${PORT}/primary" 2>/dev/null || true)
        if [ "$STATUS" = "200" ]; then
            DETECTED="$node"
            echo "[AUTO-INJECT] Current primary detected: ${DETECTED}"
            break
        fi
    done

    if [[ -z "$DETECTED" ]]; then
        echo "[AUTO-INJECT] ERROR: Could not detect primary. Aborting."
        exit 1
    fi
    TARGET_NODE="$DETECTED"
fi

INJECT_TIME=$(date +%s)

echo ""
echo "============================================="
echo "  [AUTO-INJECT] Injecting failure on ${TARGET_NODE}"
echo "============================================="
echo "FAILURE_INJECTED: ${INJECT_TIME} NODE: ${TARGET_NODE} VUS: ${VUS}" | tee -a "${FAILOVER_LOG}"

ssh "root@${TARGET_NODE}.${DOMAIN}" "systemctl stop patroni"

echo "Patroni stopped on ${TARGET_NODE}"
echo "Inject time (epoch): ${INJECT_TIME}"
echo ""
echo "============================================="
echo "  [AUTO-MONITOR] Monitoring recovery..."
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
