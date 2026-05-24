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
FAILOVER_LOG="${LOG_DIR}/${TOPOLOGY}_failover_$(date +%Y%m%d_%H%M%S).log"

IS_MM=false
if [[ "$TOPOLOGY" == mm-* ]]; then
    IS_MM=true
fi

echo "============================================="
echo "  Auto-Inject Failure Scheduler"
echo "============================================="
echo "  Target node : ${TARGET_NODE}"
echo "  Inject at   : t=${INJECT_AT_MIN}m (${INJECT_AT_SEC}s)"
echo "  Topology    : ${TOPOLOGY} (MM=${IS_MM})"
echo "============================================="

sleep "${INJECT_AT_SEC}"

if [[ "$TARGET_NODE" == "auto" ]]; then
    echo ""
    if [[ "$IS_MM" == "true" ]]; then
        echo "[AUTO-INJECT] MM topology: targeting node1 as pinned writer..."
        TARGET_NODE="node1"
    else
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
fi

INJECT_TIME=$(date +%s)

echo ""
echo "============================================="
echo "  [AUTO-INJECT] Injecting failure on ${TARGET_NODE}"
echo "============================================="
echo "FAILURE_INJECTED: ${INJECT_TIME} NODE: ${TARGET_NODE} VUS: ${VUS} TOPOLOGY: ${TOPOLOGY}" | tee -a "${FAILOVER_LOG}"

ssh "root@${TARGET_NODE}.${DOMAIN}" "systemctl stop patroni"

echo "Patroni stopped on ${TARGET_NODE}"
echo "Inject time (epoch): ${INJECT_TIME}"
echo ""
echo "============================================="
echo "  [AUTO-MONITOR] Monitoring recovery..."
echo "============================================="

TIMEOUT=120
ELAPSED=0

if [[ "$IS_MM" == "true" ]]; then
    echo "[AUTO-MONITOR] MM mode: checking surviving nodes are healthy..."

    sleep 5
    ELAPSED=5

    while [ "$ELAPSED" -lt "$TIMEOUT" ]; do
        ALL_HEALTHY=true
        for node in "${NODES[@]}"; do
            if [[ "$node" == "$TARGET_NODE" ]]; then
                continue
            fi
            STATUS=$(curl -s -o /dev/null -w "%{http_code}" \
                "http://${node}.${DOMAIN}:${PORT}/health" 2>/dev/null || true)
            if [ "$STATUS" != "200" ]; then
                ALL_HEALTHY=false
                break
            fi
        done

        if [ "$ALL_HEALTHY" = "true" ]; then
            RECOVERY_TIME=$(date +%s)
            RTO=$((RECOVERY_TIME - INJECT_TIME))
            echo ""
            echo "============================================="
            echo "  Surviving nodes are healthy!"
            echo "  Injected node ${TARGET_NODE} is down (expected during test)"
            echo "  RTO (survivor continuity): ${RTO}s"
            echo "============================================="
            echo "RECOVERY_DETECTED: ${RECOVERY_TIME} NODE: surviving RTO: ${RTO}s TOPOLOGY: ${TOPOLOGY}" \
                | tee -a "${FAILOVER_LOG}"
            exit 0
        fi

        printf "."
        sleep 1
        ELAPSED=$((ELAPSED + 1))
    done
else
    echo "[AUTO-MONITOR] MS mode: waiting for new primary election..."

    while [ "$ELAPSED" -lt "$TIMEOUT" ]; do
        for node in "${NODES[@]}"; do
            if [[ "$node" == "$TARGET_NODE" ]]; then
                continue
            fi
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
                echo "RECOVERY_DETECTED: ${RECOVERY_TIME} NODE: ${node} RTO: ${RTO}s TOPOLOGY: ${TOPOLOGY}" \
                    | tee -a "${FAILOVER_LOG}"
                exit 0
            fi
        done

        printf "."
        sleep 1
        ELAPSED=$((ELAPSED + 1))
    done
fi

echo ""
echo "ERROR: Recovery not detected within ${TIMEOUT}s timeout."
exit 1
