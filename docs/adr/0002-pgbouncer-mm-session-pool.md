# ADR 0002: PgBouncer session (MM) vs transaction (MS) pooling

- **Status:** Accepted
- **Date:** 2026-06-17

## Context

PgBouncer sits between PHP-FPM and HAProxy. The safe pooling mode depends on
the replication model behind it:

- For **ms-***, streaming replication lag is sub-millisecond and synchronous
  coordination is handled by Patroni's `synchronous_mode`. Transaction pooling
  is safe and maximizes concurrency.
- For **mm-***, replication (pglogical) is **asynchronous**. Under transaction
  pooling, successive transactions of one logical user session can be routed to
  different backend nodes (PgBouncer → HAProxy → roundrobin). Combined with
  replication lag, a transaction can read a backend that has not yet received
  the previous transaction's write, breaking read-after-write within a single
  exam/login flow.

## Decision

Set `pgbouncer_pool_mode` by topology:

- `mm-ring` / `mm-triangle` → **`session`**
- `ms-ring` / `ms-triangle` → **`transaction`**

The effective value is overridden in the inventory:

```yaml
pgbouncer_pool_mode: "{{ 'session' if topology in ['mm-ring','mm-triangle'] else 'transaction' }}"
```

## Consequences

- **Positive:** Session pooling pins a client connection to one backend for the
  duration of the session, reducing mid-session cross-node scatter under MM.
- **Negative:** Less pool efficiency under MM (server connections held longer).
  **Per-user affinity is still impossible**: PgBouncer presents a single source
  IP to HAProxy, so HAProxy's roundrobin still distributes connections across
  primaries. Real write distribution for MM is governed by HAProxy, not the
  pooler (see [ADR-0003](0003-haproxy-mm-roundrobin-no-stick.md)).
- **Neutral:** The role default remains `transaction` (the MS-appropriate
  value); MM overrides it in inventory.

## Supporting files

- `ansible/inventory/group_vars/core_node.yml` — `pgbouncer_pool_mode` override (effective value)
- `ansible/roles/pgbouncer/defaults/main.yml` — role default (`transaction`) and rationale
