#!/bin/bash
# K6 Test Runner for HA-Cluster Load Testing
# Usage: ./run.sh --topology ms-ring --scenario baseline

set -euo pipefail

TOPOLOGY="ms-ring"
SCENARIO="baseline"
OUTPUT_DIR="../docs/results"
BASE_URL=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --topology) TOPOLOGY="$2"; shift 2;;
        --scenario) SCENARIO="$2"; shift 2;;
        --base-url) BASE_URL="$2"; shift 2;;
        --help)
            echo "Usage: ./run.sh [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --topology <name>    Topology name (default: ms-ring)"
            echo "  --scenario <name>    Scenario to run: baseline, failover, stress (default: baseline)"
            echo "  --base-url <url>     Override base URL (default: from env.js)"
            echo "  --help               Show this help message"
            exit 0
            ;;
        *) echo "Unknown arg: $1"; exit 1;;
    esac
done

# Validate scenario
if [[ ! -f "scenarios/${SCENARIO}.js" ]]; then
    echo "Error: Scenario file 'scenarios/${SCENARIO}.js' not found."
    echo "Available scenarios:"
    ls -1 scenarios/*.js 2>/dev/null | sed 's|scenarios/||;s|\.js||' | sed 's/^/  - /'
    exit 1
fi

OUTPUT_FILE="${OUTPUT_DIR}/${SCENARIO}/${TOPOLOGY}_$(date +%Y%m%d_%H%M%S).json"
mkdir -p "$(dirname "$OUTPUT_FILE")"

echo "========================================"
echo " K6 HA-Cluster Load Test"
echo "========================================"
echo " Topology : $TOPOLOGY"
echo " Scenario : $SCENARIO"
echo " Output   : $OUTPUT_FILE"
echo "========================================"
echo ""

# Build K6 environment flags
K6_ENV_FLAGS="-e TOPOLOGY=${TOPOLOGY} -e SCENARIO=${SCENARIO}"
if [[ -n "$BASE_URL" ]]; then
    K6_ENV_FLAGS="${K6_ENV_FLAGS} -e BASE_URL=${BASE_URL}"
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
