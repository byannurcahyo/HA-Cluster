#!/bin/bash
# Replication lag (pglogical) untuk sebuah test result, diambil dari Prometheus
# (metric pg_replication_slots_lag_bytes = WAL backlog per node).
#
# Kenapa ini diperlukan: output test mm-* bilang "0ms (no lag detected)" karena
# run.sh query pg_replication_time_lag (pg_stat_replication.replay_lag) yg NULL
# utk logical replication. Lag pglogical yg benar = pg_replication_slots.lag_bytes.
#
# Usage:
#   bash scripts/utils/replication_lag.sh docs/results/baseline/mm-triangle_20260617_070929.json
#   bash scripts/utils/replication_lag.sh docs/results/baseline/mm-triangle_20260617_070929.json 12   # durasi menit
#   bash scripts/utils/replication_lag.sh --scan mm-triangle         # scan semua result mm-triangle
#
# Timestamp filename = waktu lokal (Asia/Jakarta, WIB UTC+7) saat k6 run;
# dikonversi ke epoch UTC utk query Prometheus.
set -euo pipefail

MON=165.22.55.50
KEY=${HOME}/.ssh/id_ed25519
PROM="http://127.0.0.1:9090/prometheus/api/v1/query_range"
Q='max by(instance)(pg_replication_slots_lag_bytes)'

query_one() {
    local FILE="$1" DUR="${2:-11}"
    local NAME DAY TS START END VUS
    NAME=$(basename "$FILE" .json)
    TS=${NAME##*_}                       # HHMMSS
    DAY=${NAME%_*}; DAY=${DAY##*_}        # YYYYMMDD
    # parse sebagai Asia/Jakarta (WIB) -> epoch (absolut, UTC)
    START=$(TZ=Asia/Jakarta date -d "${DAY:0:4}-${DAY:4:2}-${DAY:6:2} ${TS:0:2}:${TS:2:2}:${TS:4:2}" +%s)
    END=$((START + DUR*60))
    # ambil vus_max dari result (info saja)
    VUS=$(grep -o '"vus_max",[0-9]*' "$FILE" 2>/dev/null | tail -1 | cut -d, -f2 || true)
    printf "### %s  (WIB %s-%s-%s %s:%s:%s, +%sm, vus_max=%s)\n" \
        "$NAME" "${DAY:0:4}" "${DAY:4:2}" "${DAY:6:2}" "${TS:0:2}" "${TS:2:2}" "${TS:4:2}" "$DUR" "${VUS:-?}"
    ssh -i "$KEY" -o StrictHostKeyChecking=no -o ConnectTimeout=12 root@"$MON" \
        "curl -s --max-time 15 -G '$PROM' --data-urlencode 'query=$Q' \
         --data-urlencode 'start=$START' --data-urlencode 'end=$END' --data-urlencode 'step=30'" \
    | python3 -c "
import sys,json
try: d=json.load(sys.stdin)
except: print('  (parse error / prom unreachable)'); sys.exit()
r=d.get('data',{}).get('result',[])
if not r: print('  (no data in window)'); sys.exit()
best={}
for s in r:
    inst=s['metric'].get('instance','?').split('.')[0]; vals=[float(v) for _,v in s['values']]
    a,m=sum(vals)/len(vals),max(vals)
    if inst not in best or m>best[inst][1]: best[inst]=(a,m)
for inst,(a,m) in sorted(best.items()): print(f'  {inst}: avg={a/1048576:.2f}MB  max={m/1048576:.2f}MB')
alla=[float(v) for s in r for _,v in s['values']]
print(f'  -> ALL: avg={sum(alla)/len(alla)/1048576:.2f}MB  max={max(alla)/1048576:.2f}MB')
"
}

if [[ "${1:-}" == "--scan" ]]; then
    TOPO="${2:-mm-triangle}"
    for SCN in baseline failover; do
        for F in docs/results/$SCN/${TOPO}_*.json; do
            [ -f "$F" ] || continue
            DUR=11; [[ "$SCN" == "failover" ]] && DUR=15
            query_one "$F" "$DUR"; echo
        done
    done
elif [[ $# -ge 1 ]]; then
    query_one "$1" "${2:-11}"
else
    echo "Usage: $0 <result_json> [duration_min]   |   $0 --scan [topology]"
    exit 1
fi
