#!/bin/bash
set -euo pipefail

TOPOLOGY="ms-ring"
SCENARIO="baseline"
OUTPUT_DIR="../docs/results"
BASE_URL=""
VUS=""
INJECT_AT=""
INJECT_NODE="auto"
DOMAIN="byannurcahyo.my.id"
PATRONI_PORT=8008
DB_NODES=("node1" "node2" "node3")
AUTO_INJECT_PID=""
DID_INJECT=false

cleanup() {
    if [[ -n "$AUTO_INJECT_PID" ]]; then
        kill "$AUTO_INJECT_PID" 2>/dev/null || true
        echo ">>> Auto-inject process cleaned up"
    fi
}
trap cleanup EXIT

usage() {
    echo "Usage: ./run.sh [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  --topology <name>      Topology name (default: ms-ring)"
    echo "  --scenario <name>      Scenario: baseline, failover, failover-smoke, stress, smoke (default: baseline)"
    echo "  --base-url <url>       Override base URL (default: from env.js)"
    echo "  --vus <num>            Target virtual users (baseline: 100-1000, failover: any, failover-smoke: any)"
    echo "  --inject-at <min>      Auto-inject failure at this minute mark (default: failover=20, failover-smoke=4)"
    echo "  --inject-node <node>   Node to inject failure on (default: auto = current primary)"
    echo "  --help                 Show this help message"
    echo ""
    echo "Examples:"
    echo "  ./run.sh --scenario baseline --vus 1000"
    echo "  ./run.sh --scenario failover --vus 500 --inject-at 15"
    echo "  ./run.sh --scenario failover-smoke"
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --topology) TOPOLOGY="$2"; shift 2;;
        --scenario) SCENARIO="$2"; shift 2;;
        --base-url) BASE_URL="$2"; shift 2;;
        --vus) VUS="$2"; shift 2;;
        --inject-at) INJECT_AT="${2:-}"; shift 2;;
        --inject-node) INJECT_NODE="$2"; shift 2;;
        --help) usage; exit 0;;
        *) echo "Unknown arg: $1"; exit 1;;
    esac
done

if [[ ! -f "scenarios/${SCENARIO}.js" ]]; then
    echo "Error: Scenario file 'scenarios/${SCENARIO}.js' not found."
    echo "Available scenarios:"
    ls -1 scenarios/*.js 2>/dev/null | sed 's|scenarios/||;s|\.js||' | sed 's/^/  - /'
    exit 1
fi

if [[ -z "$INJECT_AT" ]] && [[ "$SCENARIO" == "failover" ]]; then
    INJECT_AT=20
elif [[ -z "$INJECT_AT" ]] && [[ "$SCENARIO" == "failover-smoke" ]]; then
    INJECT_AT=4
fi

if [[ "$SCENARIO" == "baseline" ]]; then
    VUS="${VUS:-1000}"
    if [[ ! "$VUS" =~ ^[0-9]+$ ]] || [[ "$VUS" -lt 100 || "$VUS" -gt 1000 ]]; then
        echo "Error: Invalid VUs '${VUS}'. Must be an integer between 100 and 1000."
        exit 1
    fi
elif [[ "$SCENARIO" == "failover" ]]; then
    VUS="${VUS:-1000}"
    if [[ ! "$VUS" =~ ^[0-9]+$ ]] || [[ "$VUS" -lt 50 ]]; then
        echo "Error: Invalid VUs '${VUS}'. Must be at least 50."
        exit 1
    fi
elif [[ "$SCENARIO" == "failover-smoke" ]]; then
    VUS="${VUS:-200}"
    if [[ ! "$VUS" =~ ^[0-9]+$ ]] || [[ "$VUS" -lt 10 ]]; then
        echo "Error: Invalid VUs '${VUS}'. Must be at least 10."
        exit 1
    fi
fi

OUTPUT_FILE="${OUTPUT_DIR}/${SCENARIO}/${TOPOLOGY}_$(date +%Y%m%d_%H%M%S).json"
mkdir -p "$(dirname "$OUTPUT_FILE")"

echo "========================================"
echo " K6 HA-Cluster Load Test"
echo "========================================"
echo " Topology : $TOPOLOGY"
echo " Scenario : $SCENARIO"

if [[ -n "$VUS" ]]; then
    echo " VUs      : ${VUS}"
fi

if [[ "$SCENARIO" == "baseline" ]]; then
    RAMP_UP=$(python3 -c "import math; print(min(10, max(2, math.ceil(${VUS} / 100))))" 2>/dev/null || echo 10)
    SUSTAINED=$(( 50 - RAMP_UP - 5 ))
    echo " Duration : ${RAMP_UP}m ramp-up + ${SUSTAINED}m sustained + 5m ramp-down = 50m total"
elif [[ "$SCENARIO" == "failover" ]]; then
    RAMP_UP=$(python3 -c "import math; print(min(10, max(3, math.ceil(${VUS} / 200))))" 2>/dev/null || echo 5)
    SUSTAINED=$(( 45 - RAMP_UP - 5 ))
    echo " Duration : ${RAMP_UP}m ramp-up + ${SUSTAINED}m sustained + 5m ramp-down = 45m total"
    echo " Failure  : Auto-inject at t=${INJECT_AT}m (auto-detect primary)"
elif [[ "$SCENARIO" == "failover-smoke" ]]; then
    echo " Duration : 30s ramp-up + 9m sustained + 30s ramp-down = ~10m total"
    echo " Failure  : Auto-inject at t=${INJECT_AT}m (auto-detect primary)"
fi

echo " Output   : $OUTPUT_FILE"
echo "========================================"
echo ""

K6_ENV_FLAGS="-e TOPOLOGY=${TOPOLOGY} -e SCENARIO=${SCENARIO}"
if [[ -n "$BASE_URL" ]]; then
    K6_ENV_FLAGS="${K6_ENV_FLAGS} -e BASE_URL=${BASE_URL}"
fi
if [[ -n "$VUS" ]]; then
    K6_ENV_FLAGS="${K6_ENV_FLAGS} -e VUS=${VUS}"
fi

if [[ -n "$INJECT_AT" ]] && [[ "$SCENARIO" =~ ^failover ]]; then
    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    echo ">>> Auto-failover enabled: inject + monitor in background"
    echo ">>>   Will auto-detect current primary, then stop it at t=${INJECT_AT}m"
    echo ">>>   Will auto-detect recovery and record RTO"
    echo ">>>   Will auto-restore all nodes after test completes"
    bash "${SCRIPT_DIR}/../scripts/failover/auto_inject.sh" "${INJECT_AT}" "${INJECT_NODE}" &
    AUTO_INJECT_PID=$!
    DID_INJECT=true
    echo ">>> Background PID: $AUTO_INJECT_PID"
    echo ""
fi

echo "Running K6: topology=$TOPOLOGY, scenario=$SCENARIO"
k6 run \
    ${K6_ENV_FLAGS} \
    --out json="$OUTPUT_FILE" \
    "scenarios/${SCENARIO}.js"

echo ""
echo "========================================"
echo " Test complete. Results: $OUTPUT_FILE"
echo "========================================"

if [[ "$DID_INJECT" == "true" ]]; then
    echo ""
    echo "========================================"
    echo " Restoring cluster..."
    echo "========================================"

    for node in "${DB_NODES[@]}"; do
        ssh "root@${node}.${DOMAIN}" "systemctl start patroni" 2>/dev/null || true
    done

    echo "Waiting 15s for cluster to stabilize..."
    sleep 15

    echo ""
    echo "Cluster topology after restore:"
    for node in "${DB_NODES[@]}"; do
        ROLE=$(curl -s "http://${node}.${DOMAIN}:${PATRONI_PORT}/patroni" 2>/dev/null \
            | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('role','?'))" 2>/dev/null || echo "?")
        STATE=$(curl -s "http://${node}.${DOMAIN}:${PATRONI_PORT}/patroni" 2>/dev/null \
            | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('state','?'))" 2>/dev/null || echo "?")
        echo "  ${node}: role=${ROLE}  state=${STATE}"
    done

    echo ""
    echo "Note: Injected node rejoined as REPLICA."
    echo "  Primary stays on the node elected during failover."
    echo "  To force primary back: patronictl switchover --force"
    echo "========================================"
fi
