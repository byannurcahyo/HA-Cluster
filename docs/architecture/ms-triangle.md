# Master-Slave Triangle Topology (`ms-triangle`)

## Overview

Direct streaming replication from the primary to both replicas independently. All replicas receive WAL data directly from the primary with no cascading.

## Diagram

```
                         ┌──────────┐
                         │  node1   │
                         │ PRIMARY  │
                         │  (P)     │
                         └────┬─────┘
                        ╱             ╲
           Streaming   ╱               ╲   Streaming
           (WAL)      ╱                 ╲   (WAL)
                     ▼                   ▼
              ┌──────────┐         ┌──────────┐
              │  node2   │         │  node3   │
              │ REPLICA  │         │ REPLICA  │
              │  (R1)    │         │  (R2)    │
              └──────────┘         └──────────┘

  node1(P) ──► node2(R)
  node1(P) ──► node3(R)
```

## Replication Details

| Property            | Value                                    |
|---------------------|------------------------------------------|
| Type                | Streaming (Physical / WAL-based)         |
| Mode                | Asynchronous (configurable to sync)      |
| Cascade             | No — both replicas connect to primary    |
| Slots               | Replication slots managed by Patroni     |

## Patroni Configuration

- **Scope**: `pg-cluster` (single scope for all nodes)
- **node1**: Primary, streams WAL to both node2 and node3
- **node2**: Replica of node1 (default Patroni behavior)
- **node3**: Replica of node1 (default Patroni behavior, no `replicatefrom` tag)

Both replicas use the default configuration — no special tags needed since Patroni naturally replicates from the current leader.

## Failover Behavior

1. **node2 or node3 fails**: No impact on the other replica; the surviving replica continues replicating from primary
2. **node1 (primary) fails**: Patroni promotes the replica with the highest LSN (least data loss); the other replica follows the new primary
3. **Recovery**: Failed node rejoins as replica, replicating from the current primary

## Pros

- Lower replication lag on all replicas (single hop from primary)
- No single point of replication failure between replicas
- Simpler failover logic — replicas are independent
- Better read consistency across replicas

## Cons

- Higher load on primary (2 outgoing replication streams)
- More network bandwidth consumed from primary node
- Primary becomes a bottleneck under heavy write workloads

## Expected Metrics

| Metric              | Target                    |
|---------------------|---------------------------|
| Replication Lag     | < 50ms (both replicas)    |
| RTO                 | < 30 seconds              |
| RPO                 | < 1 MB WAL data           |
