# ADR 0006: MM read-after-write mitigation

- **Status:** Accepted
- **Date:** 2026-06-17

## Context

TCExam stores login and exam sessions in `tce_sessions`, a **replicated
application table** (not a PHP session in Redis). Under MM multi-writer, HAProxy
roundrobin scatters a single user's successive requests across nodes
([ADR-0003](0003-haproxy-mm-roundrobin-no-stick.md)). Because pglogical is
**asynchronous**, a session row written on node A may not yet exist on node B
when it serves the user's next request — causing login/exam-start failures.

The gap is topology-dependent:

- **mm-ring** (cascade relay, 2-hop, 1 serial apply worker per node) is far
  worse.
- **mm-triangle** (full-mesh, 1-hop, parallel apply) is better but still
  non-zero.

With default `wal_writer_delay` (200 ms) and `synchronous_commit = off`,
propagation can lag ~200 ms per hop (doubled in the ring).

## Decision

Mitigate (not eliminate) the window for `mm-*`:

- `wal_writer_delay = "10ms"` — lower logical-decode latency vs the default
  200 ms.
- `synchronous_commit = off` (already set for MM throughput).
- Client-side login backoff in the k6 auth helper: widen (not guarantee) the
  cross-node window between the login POST and the follow-up GET.

## Consequences

- **Positive:** Meaningfully shortens the replication window; the k6 backoff
  raises the success rate of the login → exam-start sequence.
- **Negative:** This is a **band-aid**, not a fix. Per-user affinity is
  impossible (PgBouncer is a single source IP to HAProxy), so the window can
  never be closed under roundrobin. The `mm-ring` gap is inherent to the
  cascade topology and will still surface under threshold checks
  ([ADR-0005](0005-k6-uniform-thresholds.md)).
- **Neutral:** Read/write splitting is also disabled for MM for the same
  reason ([ADR-0007](0007-rw-splitting-disabled-mm.md)).

## Supporting files

- `ansible/roles/database_cluster/templates/patroni.yml.j2` — `wal_writer_delay: "10ms"`
  and `synchronous_commit: "off"` (guarded by `topology in mm-*`)
- `k6/helpers/auth.js` — login backoff between POST and GET
