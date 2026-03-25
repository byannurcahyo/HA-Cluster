# Analyzing Results

## Overview

After running K6 load tests, the reporting pipeline aggregates metrics from K6 output, Prometheus, and cluster logs to generate comparative analysis across topologies.

## Generating Reports

### Single Topology Report

```bash
make report TOPOLOGY=ms-ring
```

This runs `scripts/reporting/main.py` which:
1. Reads K6 results from `docs/results/`
2. Queries Prometheus for replication lag and node metrics during the test window
3. Generates summary tables and charts
4. Outputs to `docs/results/<topology>_report.html`

### Compare All Topologies

```bash
for topo in ms-ring ms-triangle mm-ring mm-triangle; do
  make report TOPOLOGY=$topo
done
```

## Key Metrics

### Performance Metrics

| Metric                     | Description                         | Source     |
|----------------------------|-------------------------------------|------------|
| Request Latency (p50/p95/p99) | HTTP response time percentiles    | K6         |
| Throughput (req/s)          | Requests per second                | K6         |
| Error Rate (%)              | Percentage of failed requests      | K6         |
| Transaction Duration        | End-to-end operation time          | K6         |

### Replication Metrics

| Metric                     | Description                         | Source       |
|----------------------------|-------------------------------------|--------------|
| Replication Lag (bytes)     | WAL lag between primary and replica | Prometheus   |
| Replication Lag (seconds)   | Time-based lag estimate             | Prometheus   |
| Replay LSN Delta            | Difference in replay positions     | Prometheus   |

### Failover Metrics

| Metric                     | Description                         | Source       |
|----------------------------|-------------------------------------|--------------|
| RTO (seconds)              | Recovery Time Objective              | K6 + scripts |
| RPO (bytes)                | Recovery Point Objective (data loss) | pg_wal       |
| Errors During Failover     | Total failed requests during event  | K6           |
| Time to First Error        | Seconds from failure to first error | K6           |
| Time to Recovery           | Seconds from failure to first success | K6         |

## Report Structure

The generated report includes:

1. **Executive Summary** — Key findings per topology
2. **Latency Comparison** — Box plots comparing p50/p95/p99 across topologies
3. **Throughput Comparison** — Bar charts of req/s per topology and scenario
4. **Replication Lag Timeline** — Time-series graph of lag during tests
5. **Failover Analysis** — RTO/RPO breakdown with timeline
6. **Stress Test Results** — Max throughput and breaking point analysis
7. **Recommendation** — Data-driven topology recommendation

## Interpreting Results

### Latency

- p50 < 100ms: Good for interactive use
- p95 < 500ms: Acceptable for exam submissions
- p99 < 1s: No significant outliers

### Replication Lag

- < 50ms: Excellent — near-synchronous behavior
- 50-200ms: Acceptable for most workloads
- > 500ms: Investigate — may indicate network or load issues

### Failover

- RTO < 30s: Meets high-availability requirements
- RPO < 1MB: Minimal data loss acceptable
- 0 errors during failover: Ideal (HAProxy retry handles it)

## Output Files

```
docs/results/
  ├── baseline/
  │   ├── ms-ring_summary.json
  │   ├── ms-triangle_summary.json
  │   ├── mm-ring_summary.json
  │   └── mm-triangle_summary.json
  ├── failover/
  │   └── ...
  └── stress/
      └── ...
```
