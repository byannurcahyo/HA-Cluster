# Running K6 Load Tests

## Overview

K6 load tests simulate realistic TCExam workloads against the PostgreSQL cluster to measure performance, replication lag, and failover behavior across different topologies and scenarios.

## Prerequisites

- K6 is installed on the control machine (`k6 version` to verify)
- The cluster is deployed and healthy (`make verify`)
- TCExam is seeded with test data (`make seed`)

## Available Scenarios

| Scenario    | Description                                           |
|-------------|-------------------------------------------------------|
| `baseline`  | Normal mixed workload (reads + writes) for 5 minutes  |
| `failover`  | Workload with a primary failure injected mid-test     |
| `stress`    | High-concurrency stress test to find breaking points  |

## Running Tests

### Basic Usage

```bash
make test TOPOLOGY=ms-ring SCENARIO=baseline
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
  make test TOPOLOGY=$topo SCENARIO=baseline
done
```

## Scenario Details

### Baseline (`baseline`)

- **Duration**: 5 minutes
- **VUs (Virtual Users)**: Ramp from 1 to 50 over 1 minute, hold for 3 minutes, ramp down over 1 minute
- **Workload**: 70% reads (exam queries, user lookups), 30% writes (answer submissions, exam starts)
- **Purpose**: Establish performance baseline under normal load

### Failover (`failover`)

- **Duration**: 5 minutes
- **VUs**: Constant 30 VUs
- **Failure injection**: Primary node is stopped at the 2-minute mark via `scripts/failover/inject_failure.sh`
- **Purpose**: Measure RTO (Recovery Time Objective), error rate during failover, and data consistency after recovery
- **Metrics captured**: Time to first error, time to recovery, total errors during failover window

### Stress (`stress`)

- **Duration**: 10 minutes
- **VUs**: Ramp from 1 to 200 over 3 minutes, hold for 5 minutes, ramp down over 2 minutes
- **Workload**: 50% reads, 50% writes (higher write pressure than baseline)
- **Purpose**: Identify performance limits, measure max throughput, observe replication lag under pressure

## Output

Test results are saved to:

```
docs/results/<scenario>/
  ├── <topology>_summary.json    # K6 summary output
  ├── <topology>_metrics.csv     # Time-series metrics
  └── <topology>_log.txt         # Full test log
```

## Key Metrics to Watch

| Metric                  | Description                            |
|-------------------------|----------------------------------------|
| `http_req_duration`     | Request latency (p50, p95, p99)        |
| `http_req_failed`      | Error rate                              |
| `iterations`           | Total completed iterations              |
| `replication_lag`      | Custom metric from Prometheus scrape    |
| `failover_duration`    | Time from failure to recovery (failover scenario) |
