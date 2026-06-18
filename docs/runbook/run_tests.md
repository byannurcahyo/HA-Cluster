# Running K6 Load Tests

## Overview

K6 load tests simulate realistic TCExam workloads against the PostgreSQL cluster to measure performance, replication lag, and failover behavior across different topologies and scenarios.

## Prerequisites

- K6 is installed on the control machine (`k6 version` to verify)
- The cluster is deployed and healthy (`make verify`)
- TCExam is seeded with test data (`make seed`)

## Available Scenarios

| Scenario    | Description                                           | Duration     |
|-------------|-------------------------------------------------------|--------------|
| `smoke`     | Quick validation (~3 min, fixed)                      | ~3 min       |
| `baseline`  | Normal mixed workload (reads + writes)                | Configurable |
| `failover`  | Workload with a primary failure injected mid-test     | Configurable |
| `stress`    | High-concurrency stress test to find breaking points  | Configurable |

## Running Tests

### Basic Usage

```bash
make test TOPOLOGY=ms-ring SCENARIO=baseline
```

### Custom Duration and VUs

```bash
make test TOPOLOGY=ms-ring SCENARIO=baseline VUS=500 DURATION=10
make test TOPOLOGY=ms-ring SCENARIO=failover VUS=100 DURATION=10 INJECT_AT=4
make test TOPOLOGY=ms-ring SCENARIO=stress DURATION=20
```

### Run All Scenarios for a Topology

```bash
for scenario in baseline failover stress; do
  make test TOPOLOGY=ms-ring SCENARIO=$scenario
done
```

### Run All Topologies with Baseline

```bash
for topo in ms-ring ms-triangle mm-ring mm-triangle; do
  make switch TOPOLOGY=$topo
  make verify TOPOLOGY=$topo
  make test TOPOLOGY=$topo SCENARIO=baseline DURATION=10
done
```

## Scenario Details

### Smoke (`smoke`)

- **Duration**: ~3 minutes (fixed)
- **VUs**: 50 (fixed)
- **Profile**: 30s ramp up, 2m sustain, 30s ramp down
- **Purpose**: Quick sanity check that the stack is working

### Baseline (`baseline`)

- **Duration**: Configurable via `DURATION` (default 60m, range 5–120)
- **VUs**: Configurable (default 1000, range 100–1000)
- **Profile**: Adaptive ramp-up + sustained + ramp-down (auto-calculated)
- **Workload**: 70% reads, 30% writes
- **Purpose**: Establish performance baseline under normal load

### Failover (`failover`)

- **Duration**: Configurable via `DURATION` (default 60m)
- **VUs**: Configurable (default 1000, min 50)
- **Failure injection**: Auto-injected at `INJECT_AT` (default: DURATION/3) via `scripts/failover/auto_inject.sh`
- **Short tests (≤10m)**: Thresholds automatically relaxed
- **Purpose**: Measure RTO, error rate during failover, and data consistency after recovery
- **Metrics captured**: Time to first error, time to recovery, total errors during failover window

### Stress (`stress`)

- **Duration**: Configurable via `DURATION` (default 60m)
- **Profile**: 7-stage VU pattern 0 → 500 → 1000 → 1500 → 2000 → 2500 → 0
- **Stage duration**: DURATION / 7 (proportional scaling)
- **Purpose**: Identify performance limits, measure max throughput, observe replication lag under pressure

## Output

Test results are saved to:

```
docs/results/<scenario>/
  └── <topology>_<timestamp>.json    # K6 JSON output
```

## Key Metrics to Watch

| Metric                  | Description                            |
|-------------------------|----------------------------------------|
| `http_req_duration`     | Request latency (p50, p95, p99)        |
| `http_req_failed`       | Error rate                             |
| `iterations`            | Total completed iterations             |
| `active_sessions`       | Custom gauge for active exam sessions  |
