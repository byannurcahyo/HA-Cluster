#!/bin/bash
# =============================================================================
# record_rto.sh — Monitor Patroni for recovery and record RTO
#
# Topology-aware:
#   MS: waits for any surviving node to become primary (Patroni election)
#   MM: waits for injected node to come back healthy (all nodes are primary)
# =============================================================================
set -euo pipefail

NODES=("node1" "node2" "node3")
DOMAIN="byannurcahyo.my.id"
PORT=8008
INJECT_TIME="${1:?Usage: $0 <inject_epoch_time> [inject_node] [topology]}"
INJECT_NODE="${2:-}"
TOPOLOGY="${3:-ms-ring}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="${SCRIPT_DIR}/../../docs/results/failover"

mkdir -p "$LOG_DIR"

IS_MM=false
if [[ "$TOPOLOGY" == mm-* ]]; then
    IS_MM=true
fi

echo "============================================="
echo "  Monitoring cluster recovery..."
echo "  Inject time: ${INJECT_TIME}"
echo "  Topology:    ${TOPOLOGY} (MM=${IS_MM})"
if [[ -n "$INJECT_NODE" ]]; then
    echo "  Inject node: ${INJECT_NODE}"
fi
echo "============================================="

TIMEOUT=120
ELAPSED=0

if [[ "$IS_MM" == "true" ]]; then
    if [[ -z "$INJECT_NODE" ]]; then
        echo "WARNING: MM topology but no inject_node specified. Falling back to /primary scan."
    fi

    while [ "$ELAPSED" -lt "$TIMEOUT" ]; do
        STATUS=$(curl -s -o /dev/null -w "%{http_code}" \
            "http://${INJECT_NODE}.${DOMAIN}:${PORT}/health" 2>/dev/null || true)

        if [ "$STATUS" = "200" ]; then
            RECOVERY_TIME=$(date +%s)
            RTO=$((RECOVERY_TIME - INJECT_TIME))
            echo ""
            echo "============================================="
            echo "  Recovery detected!"
            echo "  Node ${INJECT_NODE} is healthy again"
            echo "  Recovery time: ${RECOVERY_TIME}"
            echo "  RTO: ${RTO}s"
            echo "============================================="
            echo "RECOVERY_DETECTED: ${RECOVERY_TIME} NODE: ${INJECT_NODE} RTO: ${RTO}s TOPOLOGY: ${TOPOLOGY}" \
                | tee -a "${LOG_DIR}/${TOPOLOGY}_rto.log"
            exit 0
        fi

        printf "."
        sleep 1
        ELAPSED=$((ELAPSED + 1))
    done
else
    while [ "$ELAPSED" -lt "$TIMEOUT" ]; do
        for node in "${NODES[@]}"; do
            if [[ -n "$INJECT_NODE" && "$node" == "$INJECT_NODE" ]]; then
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
                echo "  Recovery time: ${RECOVERY_TIME}"
                echo "  RTO: ${RTO}s"
                echo "============================================="
                echo "RECOVERY_DETECTED: ${RECOVERY_TIME} NODE: ${node} RTO: ${RTO}s TOPOLOGY: ${TOPOLOGY}" \
                    | tee -a "${LOG_DIR}/${TOPOLOGY}_rto.log"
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
