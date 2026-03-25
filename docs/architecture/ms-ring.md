# Master-Slave Ring Topology (`ms-ring`)

## Overview

Cascading streaming replication where the primary replicates to a single replica, which in turn replicates to a second replica, forming a chain.

## Diagram

```
                    Streaming (WAL)         Streaming (WAL)
  ┌──────────┐    ────────────────►   ┌──────────┐    ────────────────►   ┌──────────┐
  │  node1   │                        │  node2   │                        │  node3   │
  │ PRIMARY  │                        │ REPLICA  │                        │ REPLICA  │
  │  (P)     │                        │  (R1)    │                        │  (R2)    │
  └──────────┘                        └──────────┘                        └──────────┘

  node1(P) ──► node2(R) ──► node3(R)
```

## Replication Details

| Property            | Value                                    |
|---------------------|------------------------------------------|
| Type                | Streaming (Physical / WAL-based)         |
| Mode                | Asynchronous (configurable to sync)      |
| Cascade             | Yes — node3 replicates from node2        |
| Slots               | Replication slots managed by Patroni     |

## Patroni Configuration

- **Scope**: `pg-cluster` (single scope for all nodes)
- **node1**: Primary, streams WAL to node2
- **node2**: Replica of node1, streams WAL to node3
- **node3**: Replica with `replicatefrom: node2` in Patroni tags

```yaml
# node3 Patroni tag configuration
tags:
  replicatefrom: node2
```

## Failover Behavior

1. **node2 fails**: node3 loses its replication source; Patroni reconfigures node3 to replicate directly from node1
2. **node1 (primary) fails**: node2 is promoted to primary; node3 follows the new primary (via node2 or directly, depending on Patroni decision)
3. **Recovery**: Failed node rejoins as replica at the end of the chain

## Pros

- Reduced replication load on primary (only 1 outgoing replication stream)
- Lower network bandwidth usage from primary
- Good for geographically distributed setups where cascading makes sense

## Cons

- node3 has higher replication lag (two hops from primary)
- node3 depends on node2 availability for replication continuity
- Slightly more complex failover logic due to cascade dependency
- If node2 fails, node3 temporarily loses replication until Patroni reconfigures

## Expected Metrics

| Metric              | Target                    |
|---------------------|---------------------------|
| Replication Lag     | < 50ms (node2), < 100ms (node3) |
| RTO                 | < 30 seconds              |
| RPO                 | < 1 MB WAL data           |
