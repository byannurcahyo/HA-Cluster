# ADR 0007: Disable read/write splitting for MM topologies

- **Status:** Accepted
- **Date:** 2026-06-17

## Context

For `ms-*`, HAProxy can split reads to replicas and writes to the primary
safely because streaming replication lag is sub-millisecond and reads quickly
reflect committed writes.

For `mm-*`, pglogical replication is **asynchronous** with non-deterministic
propagation delay. A `SELECT` on `tce_sessions` or `tce_tests_logs` routed to a
different node than the one that just received the write can miss that data,
breaking read-after-write for the exam flow (see
[ADR-0006](0006-mm-read-after-write-mitigation.md)).

## Decision

Disable read/write splitting for MM:

```yaml
tcexam_enable_rw_splitting: "{{ false if topology in ['mm-ring','mm-triangle'] else true }}"
```

All MM queries route to the **write backend** (HAProxy port 5000) to guarantee
read-after-write.

## Consequences

- **Positive:** Eliminates a class of stale-read failures under MM; every read
  can see the most recent write because it lands on a writer (and the client
  backoff / `wal_writer_delay` mitigation covers the cross-node hop).
- **Negative:** MM cannot benefit from read scaling; all traffic funnels to the
  write backends. The `mm-ring` performance gap remains inherent to the relay
  topology.
- **Neutral:** Read/write splitting stays **enabled** for `ms-*`, where it is
  safe and beneficial.

## Supporting files

- `ansible/inventory/group_vars/core_node.yml` — `tcexam_enable_rw_splitting`
  (effective value, guarded by topology)
