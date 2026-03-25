# Master-Master Ring Topology (`mm-ring`)

## Overview

Circular logical replication where each node publishes changes to the next node in the ring. All nodes are writable primaries, and data flows in one direction around the ring.

## Diagram

```
              ┌──────────┐
              │  node1   │
              │ PRIMARY  │
              │ (P1)     │
              └──┬───▲───┘
        Logical  │   │  Logical
        Pub/Sub  │   │  Pub/Sub
                 ▼   │
  ┌──────────┐       │       ┌──────────┐
  │  node2   │───────┘       │  node3   │
  │ PRIMARY  │               │ PRIMARY  │
  │ (P2)     │──────────────►│ (P3)     │
  └──────────┘   Logical     └──────────┘
                 Pub/Sub

  node1 ──► node2 ──► node3 ──► node1  (circular)
```

## Replication Details

| Property            | Value                                         |
|---------------------|-----------------------------------------------|
| Type                | Logical Replication (PostgreSQL native)        |
| Mode                | Asynchronous                                   |
| Direction           | Unidirectional ring (each node to the next)    |
| Publications        | 1 per node (publishes all DML on shared tables)|
| Subscriptions       | 1 per node (subscribes to the previous node)   |
| Loop Prevention     | `origin = 'none'` on subscriptions             |

## Patroni Configuration

- **Separate scopes**: Each node runs its own Patroni scope (standalone primary)
  - node1: scope `pg-node1`
  - node2: scope `pg-node2`
  - node3: scope `pg-node3`
- Logical replication is configured via post-bootstrap scripts
- Each subscription uses `origin = 'none'` to prevent infinite replication loops

```sql
-- Example: node2 subscribes to node1's publication
CREATE SUBSCRIPTION sub_node1_to_node2
  CONNECTION 'host=node1 dbname=tcexam user=replicator'
  PUBLICATION pub_node1
  WITH (origin = 'none', copy_data = true);
```

## Failover Behavior

1. **Single node fails**: The ring is broken; the node upstream of the failed node stops receiving acknowledgments but continues publishing. The node downstream loses its subscription source.
2. **Recovery**: When the failed node recovers, subscriptions resume and catch up from the last confirmed LSN
3. **Manual intervention**: If permanent failure, the ring must be reconfigured to skip the failed node (node upstream subscribes to node downstream instead)

## Pros

- All nodes are writable — distributes write load across the cluster
- No single primary bottleneck
- Good for workloads with geographically partitioned writes

## Cons

- Potential for write conflicts if same rows are modified on multiple nodes
- Broken ring requires manual reconfiguration
- Only DML is replicated (DDL changes must be applied manually on all nodes)
- Higher complexity in monitoring and troubleshooting
- `origin = 'none'` prevents multi-hop propagation in a single subscription cycle

## Expected Metrics

| Metric              | Target                    |
|---------------------|---------------------------|
| Replication Lag     | < 100ms between adjacent nodes |
| RTO                 | N/A (no automatic failover in ring sense) |
| RPO                 | < 5 MB per node           |
| Conflict Rate       | < 0.1% of transactions    |
