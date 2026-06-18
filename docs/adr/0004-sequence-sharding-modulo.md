# ADR 0004: Cross-node PK uniqueness via modulo sequence sharding

- **Status:** Accepted
- **Date:** 2026-06-17

## Context

In MM active-active, all three nodes insert rows concurrently and replication
converges them. They share the same `SERIAL`/`IDENTITY` sequences, so two nodes
can generate the **same primary key** at the same time. pglogical's
`last_update_wins` resolves row conflicts but **not** duplicate-key conflicts —
a colliding PK aborts replication for that row.

## Decision

Shard sequences by modulo so each node draws from a disjoint key space:

- `node1` → values `≡ 1 (mod 3)`
- `node2` → values `≡ 2 (mod 3)`
- `node3` → values `≡ 0 (mod 3)`

Implementation: for every owned sequence in the `public` schema, set
`INCREMENT BY 3` and `RESTART` at the congruent value derived from `MAX(id)`.
Single-writer MM mode resets `INCREMENT BY 1`.

## Consequences

- **Positive:** Cross-node primary-key collisions are eliminated by
  construction; replication never fails on duplicate keys.
- **Negative:** Sequences must not be reset naively. `TRUNCATE ... RESTART
  IDENTITY` resets sequences to 1 on **all** nodes, reintroducing the collision
  — so it is unsafe for MM. Per-node ID ranges leave gaps in the key space.
- **Neutral:** The sharding is applied dynamically at runtime from current
  `MAX(id)`, so it survives re-seeding without manual offset arithmetic.

## Supporting files

- `ansible/roles/pglogical_replication/templates/sequence_sharding.sql.j2` — modulo scheme,
  dynamic `RESTART` from `MAX(id)`, loop over `pg_depend` owned sequences
- `ansible/roles/pglogical_replication/tasks/sequences.yml` — applies sharding when
  `pglogical_convert_sequences` (default true)
