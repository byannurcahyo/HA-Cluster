#!/bin/bash
set -euo pipefail

TOPOLOGY="ms-ring"
SCENARIO="baseline"
OUTPUT_DIR="../docs/results"
BASE_URL=""
VUS=""
DURATION=""
INJECT_AT=""
INJECT_NODE="auto"
DOMAIN="byannurcahyo.my.id"
PATRONI_PORT=8008
DB_NODES=("node1" "node2" "node3")
PG_PASSWORD="Ooyaeboo7nahphog"
PG_USER="postgres"
PG_DB="tcexam"
PG_PORT=5432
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
    echo "  --duration <min>       Total test duration in minutes for baseline/failover (default: 60)"
    echo "  --inject-at <min>      Auto-inject failure at this minute mark (default: failover=0.3*DURATION; failover-smoke=4)"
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
        --duration) DURATION="$2"; shift 2;;
        --inject-at) INJECT_AT="${2:-}"; shift 2;;
        --inject-node) INJECT_NODE="$2"; shift 2;;
        --help) usage; exit 0;;
        *) echo "Unknown arg: $1"; exit 1;;
    esac
done

if [[ -n "$DURATION" ]]; then
    if ! [[ "$DURATION" =~ ^[0-9]+$ ]] || [[ "$DURATION" -lt 1 ]]; then
        echo "Error: Invalid DURATION '${DURATION}'. Must be a positive integer (minutes)."
        exit 1
    fi
fi

# stress has a minimum duration threshold; baseline/failover have no minimum
# (their sustained-phase formula clamps to a safe value).
if [[ "$SCENARIO" == "stress" ]] && [[ -n "$DURATION" ]] && [[ "$DURATION" -lt 20 ]]; then
    echo "Error: stress DURATION must be >= 20 (minutes)."
    exit 1
fi

if [[ ! -f "scenarios/${SCENARIO}.js" ]]; then
    echo "Error: Scenario file 'scenarios/${SCENARIO}.js' not found."
    echo "Available scenarios:"
    ls -1 scenarios/*.js 2>/dev/null | sed 's|scenarios/||;s|\.js||' | sed 's/^/  - /'
    exit 1
fi

if [[ -z "$INJECT_AT" ]] && [[ "$SCENARIO" == "failover" ]]; then
    # Inject at 30% of the total test duration (e.g. DURATION=10 -> t=3m).
    _INJ_DUR="${DURATION:-60}"
    INJECT_AT=$(python3 -c "print(round(${_INJ_DUR} * 0.3))")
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
    TOTAL_MIN="${DURATION:-60}"
    SUSTAINED=$(( TOTAL_MIN - RAMP_UP - 5 ))
    echo " Duration : ${RAMP_UP}m ramp-up + ${SUSTAINED}m sustained + 5m ramp-down = ${TOTAL_MIN}m total"
    echo " Exam     : users start any time within the ${TOTAL_MIN}m window"
elif [[ "$SCENARIO" == "failover" ]]; then
    RAMP_UP=$(python3 -c "import math; print(min(10, max(3, math.ceil(${VUS} / 200))))" 2>/dev/null || echo 5)
    TOTAL_MIN="${DURATION:-60}"
    SUSTAINED=$(( TOTAL_MIN - RAMP_UP - 5 ))
    echo " Duration : ${RAMP_UP}m ramp-up + ${SUSTAINED}m sustained + 5m ramp-down = ${TOTAL_MIN}m total"
    echo " Failure  : Auto-inject at t=${INJECT_AT}m (auto-detect primary)"
    echo " Exam     : users terminated if exceeding the exam time limit"
elif [[ "$SCENARIO" == "failover-smoke" ]]; then
    echo " Duration : 30s ramp-up + 9m sustained + 30s ramp-down = ~10m total"
    echo " Failure  : Auto-inject at t=${INJECT_AT}m (auto-detect primary)"
elif [[ "$SCENARIO" == "stress" ]]; then
    _STRESS_MIN="${DURATION:-60}"
    echo " Duration : 5 stages (0 -> 100 -> 500 -> 1000 -> 2000 -> 0), ${_STRESS_MIN}m total"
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
if [[ -n "$DURATION" ]]; then
    K6_ENV_FLAGS="${K6_ENV_FLAGS} -e DURATION=${DURATION}"
fi

if [[ -n "$INJECT_AT" ]] && [[ "$SCENARIO" =~ ^failover ]]; then
    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    echo ">>> Auto-failover enabled: inject + monitor in background"
    echo ">>>   Will auto-detect current primary, then stop it at t=${INJECT_AT}m"
    echo ">>>   Will auto-detect recovery and record RTO"
    echo ">>>   Will auto-restore all nodes after test completes"
    bash "${SCRIPT_DIR}/../scripts/failover/auto_inject.sh" "${INJECT_AT}" "${INJECT_NODE}" "${TOPOLOGY}" "${VUS}" &
    AUTO_INJECT_PID=$!
    DID_INJECT=true
    echo ">>> Background PID: $AUTO_INJECT_PID"
    echo ""
fi

echo "Running K6: topology=$TOPOLOGY, scenario=$SCENARIO"
K6_EXIT_CODE=0
k6 run \
    ${K6_ENV_FLAGS} \
    --out json="$OUTPUT_FILE" \
    "scenarios/${SCENARIO}.js" || K6_EXIT_CODE=$?

echo ""
echo "========================================"
echo " Test complete. Results: $OUTPUT_FILE"
echo "========================================"

if [[ "$SCENARIO" != "failover"* ]] && [[ "$TOPOLOGY" == mm-* ]]; then
    echo ""
    echo "========================================"
    echo " Post-Baseline Replication Health Check"
    echo "========================================"
    echo "Checking subscription status across all nodes..."
    ALL_ACTIVE=true
    for node in "${DB_NODES[@]}"; do
        SUB_STATUS=$(ssh "root@${node}.${DOMAIN}" \
            "psql -U postgres -d tcexam -t -A -c \"SELECT subname, CASE WHEN pid IS NOT NULL THEN 'active' ELSE 'inactive' END FROM pg_stat_subscription WHERE subname LIKE 'sub_%%' ORDER BY subname;\"" 2>/dev/null || echo "unreachable")
        echo "  ${node}:"
        echo "$SUB_STATUS" | while IFS= read -r line; do
            [[ -n "$line" ]] && echo "    $line"
        done
        if echo "$SUB_STATUS" | grep -q "inactive"; then
            ALL_ACTIVE=false
        fi
    done

    if [[ "$ALL_ACTIVE" != "true" ]]; then
        echo ""
        echo "  WARNING: Some subscriptions are INACTIVE!"
        echo "  Logical replication is NOT working properly."
        echo "  Data written to the primary node will NOT propagate to other nodes."
    else
        echo "  All subscriptions active."
    fi

    echo ""
    echo "Checking row count parity..."
    VENV_PY="../venv_reporting/bin/python3"
    if [[ -x "$VENV_PY" ]]; then
        PG_PASSWORD="$(cd ../ansible && ansible localhost -m debug -a "var=postgresql_superuser_password" -e "@vault/secrets.yml" --vault-password-file .vault-password 2>/dev/null | grep '"postgresql_superuser_password"' | head -1 | sed "s/.*: \"//" | sed 's/".*//')" || true
        if [[ -n "$PG_PASSWORD" ]]; then
            PG_PASSWORD="$PG_PASSWORD" "$VENV_PY" ../scripts/failover/verify_consistency.py --user postgres --db tcexam --topology "$TOPOLOGY" --lag-tolerance 10 || true
        else
            echo "  WARNING: Could not extract PG password from vault. Skipping."
        fi
    else
        echo "  WARNING: venv_reporting not found. Skipping."
    fi
    echo "========================================"
fi

if [[ "$SCENARIO" == "failover-smoke" ]]; then
    echo ""
    echo "█ FAILOVER SMOKE RESULTS"
    echo ""
    echo "{"
    echo "  \"failover_smoke\": {"
    echo "    \"vus\": ${VUS},"
    echo "    \"duration_total\": \"~10m\","
    echo "    \"inject_at\": \"${INJECT_AT}m (auto)\","
    echo "    \"rto_note\": \"RTO is measured by auto_inject.sh. See {topology}_failover.log.\""
    echo "  }"
    echo "}"
elif [[ "$SCENARIO" == "failover" ]]; then
    echo ""
    echo "█ FAILOVER RESULTS"
    echo ""
    echo "{"
    echo "  \"failover\": {"
    echo "    \"vus\": ${VUS},"
    echo "    \"duration_total_min\": 60,"
    echo "    \"rto_note\": \"RTO is measured by auto_inject.sh via Patroni /primary polling. See {topology}_failover.log.\""
    echo "  }"
    echo "}"
elif [[ "$SCENARIO" == "stress" ]]; then
    echo ""
    echo "█ STRESS RESULTS"
    echo ""
    echo "{"
    echo "  \"stress\": {"
    echo "    \"vus_peak\": 2500,"
    echo "    \"vu_stages\": [500, 1000, 1500, 2000, 2500],"
    echo "    \"duration_total_min\": 60,"
    if [[ "$TOPOLOGY" == mm-* ]]; then
        echo "    \"mm_mode\": \"multi-writer\","
        echo "    \"mm_thresholds\": \"p95<2000ms, error<10%, success>90%\","
    fi
    echo "    \"output\": \"$OUTPUT_FILE\""
    echo "  }"
    echo "}"
fi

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

    IS_MM=false
    if [[ "$TOPOLOGY" == mm-* ]]; then
        IS_MM=true
    fi

    if [[ "$IS_MM" == "true" ]]; then
        echo ""
        echo "Cleaning up stale replication slots on all nodes..."
        for node in "${DB_NODES[@]}"; do
            ssh "root@${node}.${DOMAIN}" \
                "psql -U postgres -d tcexam -c \"SELECT pg_drop_replication_slot(slot_name) FROM pg_replication_slots WHERE slot_name LIKE 'sub_%%' AND active = false;\"" 2>/dev/null || true
        done

        echo "Reactivating inactive logical replication subscriptions..."
        for node in "${DB_NODES[@]}"; do
            INACTIVE=$(ssh "root@${node}.${DOMAIN}" \
                "psql -U postgres -d tcexam -t -A -c \"SELECT s.subname, s.subconninfo, s.subpublications[1] FROM pg_subscription s LEFT JOIN pg_stat_subscription ps ON s.subname = ps.subname WHERE s.subname LIKE 'sub_%%' AND ps.pid IS NULL;\"" 2>/dev/null || true)
            if [[ -n "$INACTIVE" ]]; then
                while IFS='|' read -r sub_name conn_info publication; do
                    sub_name=$(echo "$sub_name" | xargs)
                    conn_info=$(echo "$conn_info" | xargs)
                    publication=$(echo "$publication" | xargs | tr -d '{}')
                    if [[ -z "$sub_name" ]]; then continue; fi
                    echo "  ${node}: Recreating ${sub_name}..."
                    ssh "root@${node}.${DOMAIN}" \
                        "psql -U postgres -d tcexam <<'EOSQL'
ALTER SUBSCRIPTION ${sub_name} DISABLE;
ALTER SUBSCRIPTION ${sub_name} SET (slot_name = NONE);
DROP SUBSCRIPTION IF EXISTS ${sub_name};
EOSQL
" 2>/dev/null || true
                    ssh "root@${node}.${DOMAIN}" \
                        "psql -U postgres -d tcexam -c \"CREATE SUBSCRIPTION ${sub_name} CONNECTION '${conn_info}' PUBLICATION ${publication} WITH (copy_data = false, origin = none);\"" 2>&1 || true
                done <<< "$INACTIVE"
            fi
        done
        echo "Waiting 10s for subscriptions to reconnect..."
        sleep 10

        echo "Verifying all subscriptions (retrying any still inactive)..."
        for attempt in 1 2 3; do
            STILL_INACTIVE=false
            for node in "${DB_NODES[@]}"; do
                INACTIVE2=$(ssh "root@${node}.${DOMAIN}" \
                    "psql -U postgres -d tcexam -t -A -c \"SELECT s.subname, s.subconninfo, s.subpublications[1] FROM pg_subscription s LEFT JOIN pg_stat_subscription ps ON s.subname = ps.subname WHERE s.subname LIKE 'sub_%%' AND ps.pid IS NULL;\"" 2>/dev/null || true)
                if [[ -n "$INACTIVE2" ]]; then
                    STILL_INACTIVE=true
                    while IFS='|' read -r sub_name conn_info publication; do
                        sub_name=$(echo "$sub_name" | xargs)
                        conn_info=$(echo "$conn_info" | xargs)
                        publication=$(echo "$publication" | xargs | tr -d '{}')
                        [[ -z "$sub_name" ]] && continue
                        echo "  ${node}: Retry ${attempt} - Recreating ${sub_name}..."
                        ssh "root@${node}.${DOMAIN}" \
                            "psql -U postgres -d tcexam <<'EOSQL2'
ALTER SUBSCRIPTION ${sub_name} DISABLE;
ALTER SUBSCRIPTION ${sub_name} SET (slot_name = NONE);
DROP SUBSCRIPTION IF EXISTS ${sub_name};
EOSQL2
" 2>/dev/null || true
                        sleep 2
                        ssh "root@${node}.${DOMAIN}" \
                            "psql -U postgres -d tcexam -c \"CREATE SUBSCRIPTION ${sub_name} CONNECTION '${conn_info}' PUBLICATION ${publication} WITH (copy_data = false, origin = none);\"" 2>&1 || true
                    done <<< "$INACTIVE2"
                fi
            done
            [[ "$STILL_INACTIVE" == "false" ]] && break
            sleep 5
        done

        echo "Ensuring full mesh (each node has subs to all others)..."
        for node in "${DB_NODES[@]}"; do
            for other_node in "${DB_NODES[@]}"; do
                [[ "$node" == "$other_node" ]] && continue
                expected_sub="sub_${node}_from_${other_node}"
                exists=$(ssh "root@${node}.${DOMAIN}" \
                    "psql -U postgres -d tcexam -t -A -c \"SELECT COUNT(*) FROM pg_subscription WHERE subname = '${expected_sub}';\"" 2>/dev/null || echo "0")
                if [[ "$(echo "$exists" | xargs)" == "0" ]]; then
                    echo "  ${node}: Creating missing ${expected_sub}..."
                    ssh "root@${other_node}.${DOMAIN}" \
                        "psql -U postgres -d tcexam -c \"SELECT pg_drop_replication_slot(slot_name) FROM pg_replication_slots WHERE slot_name = '${expected_sub}' AND active = false;\"" 2>/dev/null || true
                    ssh "root@${node}.${DOMAIN}" \
                        "psql -U postgres -d tcexam -c \"CREATE SUBSCRIPTION ${expected_sub} CONNECTION 'host=${other_node}.${DOMAIN} port=${PG_PORT} dbname=${PG_DB} user=${PG_USER} password=${PG_PASSWORD}' PUBLICATION pub_${other_node} WITH (copy_data = false, origin = none);\"" 2>&1 || true
                fi
            done
        done
        sleep 5

        echo "Subscription status after reactivation:"
        for node in "${DB_NODES[@]}"; do
            STATUS=$(ssh "root@${node}.${DOMAIN}" \
                "psql -U postgres -d tcexam -t -A -c \"SELECT subname, CASE WHEN pid IS NOT NULL THEN 'active' ELSE 'inactive' END FROM pg_stat_subscription WHERE subname LIKE 'sub_%%' ORDER BY subname;\"" 2>/dev/null || echo "  unreachable")
            echo "  ${node}:"
            echo "$STATUS" | while IFS= read -r line; do
                [[ -n "$line" ]] && echo "    $line"
            done
        done
    fi

    echo ""
    if [[ "$IS_MM" == "true" ]]; then
        echo "Note: MM topology — injected node rejoins as PRIMARY."
        echo "  All nodes are independent primaries with logical replication."
    else
        echo "Note: Injected node rejoined as REPLICA."
        echo "  Primary stays on the node elected during failover."
        echo "  To force primary back: patronictl switchover --force"
    fi
    
    echo "========================================"

    echo ""
    echo "========================================"
    echo " Failover Results Summary"
    echo "========================================"
    FAILOVER_LOG_DIR="../docs/results/failover"
    LATEST_LOG=$(ls -t "${FAILOVER_LOG_DIR}/${TOPOLOGY}_failover_"*.log 2>/dev/null | head -1)
    if [[ -n "$LATEST_LOG" && -f "$LATEST_LOG" ]]; then
        echo ""
        echo "  Log: $(basename "$LATEST_LOG")"
        grep -E "^(FAILURE_INJECTED|RECOVERY_DETECTED):" "$LATEST_LOG" | tail -2
    else
        LEGACY_LOG="${FAILOVER_LOG_DIR}/${TOPOLOGY}_failover.log"
        if [[ -f "$LEGACY_LOG" ]]; then
            echo ""
            grep -E "^(FAILURE_INJECTED|RECOVERY_DETECTED):" "$LEGACY_LOG" | tail -2
        else
            echo "  Failover log not found."
        fi
    fi

    echo ""
    echo "========================================"
    echo " Running data consistency check..."
    echo "========================================"
    VENV_PY="../venv_reporting/bin/python3"
    if [[ -x "$VENV_PY" ]]; then
        PG_PASSWORD="$(cd ../ansible && ansible localhost -m debug -a "var=postgresql_superuser_password" -e "@vault/secrets.yml" --vault-password-file .vault-password 2>/dev/null | grep '"postgresql_superuser_password"' | head -1 | sed "s/.*: \"//" | sed 's/".*//')" || true
        if [[ -n "$PG_PASSWORD" ]]; then
            PG_PASSWORD="$PG_PASSWORD" "$VENV_PY" ../scripts/failover/verify_consistency.py --user postgres --db tcexam --topology "$TOPOLOGY"
        else
            echo "  WARNING: Could not extract PG password from vault. Skipping consistency check."
            echo "  Run manually: PG_PASSWORD=<pass> make consistency-check"
        fi
    else
        echo "  WARNING: venv_reporting not found. Skipping consistency check."
        echo "  Run manually: make consistency-check"
    fi
fi

exit $K6_EXIT_CODE
