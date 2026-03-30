#!/bin/bash
# =============================================================================
# cluster_status.sh — Quick cluster health check via Patroni REST API
# =============================================================================
set -euo pipefail

NODES=("node1" "node2" "node3")
DOMAIN="byannurcahyo.my.id"
PORT=8008

# Get current topology from node_exporter metric endpoint
TOPOLOGY=$(curl -s --connect-timeout 3 "http://node1.${DOMAIN}:9100/metrics" 2>/dev/null | \
    grep '^cluster_topology_info' | \
    sed -n 's/.*topology="\([^"]*\)".*/\1/p' | head -1)
TOPO_TYPE=$(curl -s --connect-timeout 3 "http://node1.${DOMAIN}:9100/metrics" 2>/dev/null | \
    grep '^cluster_topology_info' | \
    sed -n 's/.*type="\([^"]*\)".*/\1/p' | head -1)

# Default to unknown if empty
TOPOLOGY=${TOPOLOGY:-unknown}
TOPO_TYPE=${TOPO_TYPE:-unknown}

echo "============================================="
echo "  HA-Cluster Status Check"
echo "  $(date -u '+%Y-%m-%d %H:%M:%S UTC')"
echo "  Topology: ${TOPOLOGY} (${TOPO_TYPE})"
echo "============================================="
echo ""

ALL_HEALTHY=true

for node in "${NODES[@]}"; do
    FQDN="${node}.${DOMAIN}"
    URL="http://${FQDN}:${PORT}/patroni"

    printf "%-12s " "${node}:"

    RESPONSE=$(curl -s --connect-timeout 5 --max-time 10 "${URL}" 2>/dev/null) || {
        echo "UNREACHABLE"
        ALL_HEALTHY=false
        continue
    }

    # Parse key fields from JSON response
    ROLE=$(echo "$RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin).get('role','unknown'))" 2>/dev/null || echo "unknown")
    STATE=$(echo "$RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin).get('state','unknown'))" 2>/dev/null || echo "unknown")
    TIMELINE=$(echo "$RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin).get('timeline','?'))" 2>/dev/null || echo "?")
    LAG=$(echo "$RESPONSE" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('xlog',{}).get('replayed_location','N/A'))" 2>/dev/null || echo "N/A")

    if [ "$STATE" != "running" ]; then
        ALL_HEALTHY=false
    fi

    echo "role=${ROLE}  state=${STATE}  timeline=${TIMELINE}  xlog=${LAG}"
done

echo ""
echo "---------------------------------------------"
if [ "$ALL_HEALTHY" = true ]; then
    echo "  Cluster: HEALTHY"
else
    echo "  Cluster: DEGRADED"
fi
echo "---------------------------------------------"
