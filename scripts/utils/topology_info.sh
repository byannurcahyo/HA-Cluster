#!/bin/bash
# =============================================================================
# topology_info.sh — Show current active topology from Patroni configuration
# =============================================================================
set -euo pipefail

NODES=("node1" "node2" "node3")
DOMAIN="byannurcahyo.my.id"
PORT=8008

echo "============================================="
echo "  HA-Cluster Topology Information"
echo "  $(date -u '+%Y-%m-%d %H:%M:%S UTC')"
echo "============================================="
echo ""

# -- Collect cluster state from each node ---------------------------------

PRIMARY=""
REPLICAS=()

for node in "${NODES[@]}"; do
    FQDN="${node}.${DOMAIN}"

    # Check if this node is the primary
    HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" \
        --connect-timeout 5 --max-time 10 \
        "http://${FQDN}:${PORT}/primary" 2>/dev/null || echo "000")

    if [ "$HTTP_CODE" = "200" ]; then
        PRIMARY="${node}"
    fi

    # Check if replica
    HTTP_CODE_REPLICA=$(curl -s -o /dev/null -w "%{http_code}" \
        --connect-timeout 5 --max-time 10 \
        "http://${FQDN}:${PORT}/replica" 2>/dev/null || echo "000")

    if [ "$HTTP_CODE_REPLICA" = "200" ]; then
        REPLICAS+=("${node}")
    fi
done

echo "Current Primary:  ${PRIMARY:-NONE DETECTED}"
echo "Current Replicas: ${REPLICAS[*]:-NONE DETECTED}"
echo ""

# -- Determine topology type from Patroni config -------------------------

if [ -n "$PRIMARY" ]; then
    FQDN="${PRIMARY}.${DOMAIN}"
    CONFIG=$(curl -s --connect-timeout 5 --max-time 10 \
        "http://${FQDN}:${PORT}/config" 2>/dev/null) || CONFIG="{}"

    # Extract replication mode indicators
    SYNC_MODE=$(echo "$CONFIG" | python3 -c "
import sys, json
c = json.load(sys.stdin)
if c.get('synchronous_mode'):
    print('synchronous')
elif c.get('synchronous_mode_strict'):
    print('synchronous_strict')
else:
    print('asynchronous')
" 2>/dev/null || echo "unknown")

    echo "Replication Mode: ${SYNC_MODE}"
    echo ""

    # -- Node connectivity summary (who replicates from whom) --------------
    echo "--- Node Details ---"
    for node in "${NODES[@]}"; do
        NODE_FQDN="${node}.${DOMAIN}"
        RESPONSE=$(curl -s --connect-timeout 5 --max-time 10 \
            "http://${NODE_FQDN}:${PORT}/patroni" 2>/dev/null) || RESPONSE="{}"

        ROLE=$(echo "$RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin).get('role','unknown'))" 2>/dev/null || echo "unknown")
        STATE=$(echo "$RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin).get('state','unknown'))" 2>/dev/null || echo "unknown")
        TIMELINE=$(echo "$RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin).get('timeline','?'))" 2>/dev/null || echo "?")

        printf "  %-8s  role=%-10s  state=%-10s  timeline=%s\n" "${node}" "${ROLE}" "${STATE}" "${TIMELINE}"
    done
else
    echo "WARNING: No primary node detected. Cluster may be in a failover state."
fi

echo ""
echo "============================================="
