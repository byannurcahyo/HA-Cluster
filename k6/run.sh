#!/bin/bash
# K6 Test Runner for HA-Cluster Load Testing
# Usage: ./run.sh --topology ms-ring --scenario baseline --vus 1000
#   Baseline: fixed 50m total, custom VUs (100-1000)

set -euo pipefail

TOPOLOGY="ms-ring"
SCENARIO="baseline"
OUTPUT_DIR="../docs/results"
BASE_URL=""
VUS=""

usage() {
    echo "Usage: ./run.sh [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  --topology <name>    Topology name (default: ms-ring)"
    echo "  --scenario <name>    Scenario: baseline, failover, stress, smoke (default: baseline)"
    echo "  --base-url <url>     Override base URL (default: from env.js)"
    echo "  --vus <num>          [baseline] Target virtual users, range 100-1000 (default: 1000)"
    echo "  --help               Show this help message"
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --topology) TOPOLOGY="$2"; shift 2;;
        --scenario) SCENARIO="$2"; shift 2;;
        --base-url) BASE_URL="$2"; shift 2;;
        --vus) VUS="$2"; shift 2;;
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

if [[ "$SCENARIO" == "baseline" ]]; then
    VUS="${VUS:-1000}"

    if [[ ! "$VUS" =~ ^[0-9]+$ ]] || [[ "$VUS" -lt 100 || "$VUS" -gt 1000 ]]; then
        echo "Error: Invalid VUs '${VUS}'. Must be an integer between 100 and 1000."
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

if [[ "$SCENARIO" == "baseline" ]]; then
    RAMP_UP=$(python3 -c "import math; print(min(10, max(2, math.ceil(${VUS} / 100))))" 2>/dev/null || echo 10)
    SUSTAINED=$(( 50 - RAMP_UP - 5 ))
    echo " VUs      : ${VUS}"
    echo " Duration : ${RAMP_UP}m ramp-up + ${SUSTAINED}m sustained + 5m ramp-down = 50m total"
    echo " Questions: 30 per exam, think time 15s-75s per question"
fi

echo " Output   : $OUTPUT_FILE"
echo "========================================"
echo ""

K6_ENV_FLAGS="-e TOPOLOGY=${TOPOLOGY} -e SCENARIO=${SCENARIO}"
if [[ -n "$BASE_URL" ]]; then
    K6_ENV_FLAGS="${K6_ENV_FLAGS} -e BASE_URL=${BASE_URL}"
fi
if [[ "$SCENARIO" == "baseline" ]]; then
    K6_ENV_FLAGS="${K6_ENV_FLAGS} -e VUS=${VUS}"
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
