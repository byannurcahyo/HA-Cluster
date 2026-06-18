# Architecture Decision Records

This directory records the significant architectural and operational decisions
made in the HA-Cluster project. Each ADR is a short, immutable document that
captures **why** a choice was made — the context, the decision, and its
consequences — so the reasoning survives the people who made it.

These ADRs are the **single source of truth for design rationale**. Inline
source comments should stay terse and link here rather than restating the
reasoning.

> **Relationship to living docs:** `docs/config/` is the source of truth for
> current configuration *values*. These ADRs are the source of truth for the
> *reasoning* behind those values. Historical design notes live (frozen) under
> `docs/superpowers/`.

## Index

| ADR | Title |
|-----|-------|
| [0001](0001-pglogical-mm-engine.md) | Use pglogical as the multi-master replication engine |
| [0002](0002-pgbouncer-mm-session-pool.md) | PgBouncer session (MM) vs transaction (MS) pooling |
| [0003](0003-haproxy-mm-roundrobin-no-stick.md) | HAProxy roundrobin, no source-stickiness for MM |
| [0004](0004-sequence-sharding-modulo.md) | Cross-node PK uniqueness via modulo sequence sharding |
| [0005](0005-k6-uniform-thresholds.md) | Uniform K6 thresholds across all topologies |
| [0006](0006-mm-read-after-write-mitigation.md) | MM read-after-write mitigation (wal_writer_delay + login backoff) |
| [0007](0007-rw-splitting-disabled-mm.md) | Disable read/write splitting for MM topologies |
| [0008](0008-core-direct-scrape-pushgateway-supplemental.md) | Scrape core node directly; Pushgateway is supplemental |

## Template

See [`0000-template.md`](0000-template.md). New ADRs take the next free number
and a short kebab-case slug.
