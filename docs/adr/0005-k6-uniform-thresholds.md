# ADR 0005: Uniform K6 thresholds across all topologies

- **Status:** Accepted
- **Date:** 2026-06-17

## Context

The benchmark compares four topologies (`ms-ring`, `ms-triangle`, `mm-ring`,
`mm-triangle`) under identical load. To compare them **fairly**, the pass/fail
criteria must be identical. Per-topology relaxation would hide the very
differences the benchmark exists to measure.

## Decision

Apply the same strict base thresholds (error rate, write/read success rate,
latency) to **all** topologies. The `mmConsistencyFloor` map is kept empty and
`applyTopology()` is a no-op, so no topology receives a relaxed floor.

## Consequences

- **Positive:** A failing threshold is a comparable, topology-attributable
  result rather than a tuned-away artifact.
- **Negative:** `mm-ring` may legitimately **fail** `error_rate` /
  `write_success_rate` even in smoke: its 2-hop cascade relay plus async
  pglogical apply gives an inherent read-after-write cost that no pooling
  change removes. **That failure is the benchmark result, not a regression.**
- **Neutral:** A relaxation mechanism exists (the empty `mmConsistencyFloor`
  map) and can be populated if a future scenario needs a deliberately relaxed
  floor for MM.

## Supporting files

- `k6/thresholds.js` — `mmConsistencyFloor = {}`, `applyTopology()` no-op
