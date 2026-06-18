# ADR 0001: Use pglogical as the multi-master replication engine

- **Status:** Accepted
- **Date:** 2026-06-17

## Context

The `mm-ring` and `mm-triangle` topologies are **active-active multi-master**:
all three DB nodes accept writes and must converge. We evaluated three engines:

- **Native logical replication (pub/sub).** Ships with PostgreSQL, but provides
  **no conflict resolution** — concurrent writes to the same row abort
  replication rather than converge.
- **pglogical.** A pure PGDG apt extension (no patched PostgreSQL). Provides
  `conflict_resolution = last_update_wins`, replication sets, and forward
  origin control for ring vs mesh wiring.
- **Spock / pgEdge.** Offer richer multi-master semantics, but require a
  **patched PostgreSQL** build, which is incompatible with our stock
  PostgreSQL 17 from PGDG.

## Decision

Use **pglogical** (PGDG apt package `postgresql-17-plogical`) as the MM
replication engine. Configure for `mm-*` topologies:

- `shared_preload_libraries = 'pglogical'`
- `wal_level = logical`
- `pglogical.conflict_resolution = 'last_update_wins'`
- `track_commit_timestamp = 'on'` (enables last-writer detection)
- `mm-triangle` = full-mesh, `forward_origins = '{}'` (6 subscriptions)
- `mm-ring` = cascading relay, `forward_origins = '{all}'` (3 subscriptions)

## Consequences

- **Positive:** Runs on stock PostgreSQL 17; no patched binaries to maintain.
  `last_update_wins` gives deterministic convergence for row conflicts.
- **Negative:** Replication is **asynchronous** — no read-after-write guarantee
  (see [ADR-0006](0006-mm-read-after-write-mitigation.md)). Sequence/PK
  conflicts are not resolved by pglogical and need separate handling
  ([ADR-0004](0004-sequence-sharding-modulo.md)). `last_update_wins` silently
  discards the losing concurrent write.
- **Neutral:** The deprecated native-logical-replication approach
  (`logical_replication` role, `origin = 'none'`) is replaced by
  `pglogical_replication`; this ADR is the only place that superseded approach
  is described.

## Supporting files

- `ansible/roles/pglogical_replication/` — provider/subscriber setup, ring vs mesh
- `ansible/roles/database_cluster/templates/patroni.yml.j2` — `shared_preload_libraries`,
  `conflict_resolution`, `track_commit_timestamp`, `wal_level` (guarded by `topology`)
- `ansible/roles/database_cluster/tasks/main.yml` — pglogical apt install
- `ansible/playbooks/deploy.yml` — `pglogical_replication` role applied `when: topology in mm-*`
