# ADR 0003: HAProxy roundrobin, no source-stickiness for MM

- **Status:** Accepted
- **Date:** 2026-06-17

## Context

In MM multi-writer mode, writes should be distributed across all three
primaries (active-active). The request path is PHP-FPM → PgBouncer → HAProxy.
Because PgBouncer is the only client of HAProxy, **all** traffic to HAProxy
arrives from a single source IP.

## Decision

In the MM multi-writer write backend, use:

```
balance roundrobin
```

and explicitly **do not** use `stick on src` (or any source-based stick table).

## Consequences

- **Positive:** Writes are spread evenly across all primaries — this is the
  defining behavior of multi-writer mode.
- **Negative:** Per-user and per-request affinity is impossible. A user's
  successive requests land on different nodes, which, combined with async
  pglogical replication, is the root cause of the MM read-after-write gap
  (see [ADR-0006](0006-mm-read-after-write-mitigation.md)). `stick on src` is
  a tempting but incorrect fix: because the source IP is always PgBouncer, it
  would pin **all** writes to a single node and silently collapse
  multi-writer mode to single-writer.
- **Neutral:** In single-writer MM mode, the non-writer nodes are marked
  `backup` so traffic still funnels to the single designated writer.

## Supporting files

- `ansible/roles/loadbalancer/templates/haproxy.cfg.j2` — `balance roundrobin` in the
  `pg_write_backend` for `mm-* and mm_write_mode == 'multi-writer'`; `/health` check endpoint
