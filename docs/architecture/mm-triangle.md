# Master-Master Triangle Topology (`mm-triangle`)

## Overview

Full-mesh bidirectional logical replication where every node publishes to and subscribes from every other node. All three nodes are writable primaries with complete data copies.

## Diagram

```
                    ┌──────────┐
                    │  node1   │
                    │ PRIMARY  │
                    │ (P1)     │
                    └──┬───┬───┘
              Pub/Sub  │   │  Pub/Sub
              ┌────────┘   └────────┐
              │                     │
              ▼                     ▼
       ┌──────────┐         ┌──────────┐
       │  node2   │◄───────►│  node3   │
       │ PRIMARY  │ Pub/Sub │ PRIMARY  │
       │ (P2)     │         │ (P3)     │
       └──────────┘         └──────────┘

  node1 ◄──► node2  (bidirectional)
  node2 ◄──► node3  (bidirectional)
  node3 ◄──► node1  (bidirectional)
```

## Replication Details

| Property            | Value                                            |
|---------------------|--------------------------------------------------|
| Type                | Logical Replication (PostgreSQL native)           |
| Mode                | Asynchronous                                      |
| Direction           | Full mesh — bidirectional between all pairs       |
| Publications        | 1 per node (publishes all DML on shared tables)  |
| Subscriptions       | 2 per node (subscribes to both other nodes)       |
| Total Channels      | 6 subscription channels (2 per node x 3 nodes)    |
| Loop Prevention     | `origin = 'none'` on all subscriptions            |

## Patroni Configuration

- **Separate scopes**: Each node runs its own Patroni scope (standalone primary)
  - node1: scope `pg-node1`
  - node2: scope `pg-node2`
  - node3: scope `pg-node3`
- Each node has 1 publication and 2 subscriptions

```sql
-- Example: node1 setup
CREATE PUBLICATION pub_node1 FOR ALL TABLES;

CREATE SUBSCRIPTION sub_node2_to_node1
  CONNECTION 'host=node2 dbname=tcexam user=replicator'
  PUBLICATION pub_node2
  WITH (origin = 'none', copy_data = false);

CREATE SUBSCRIPTION sub_node3_to_node1
  CONNECTION 'host=node3 dbname=tcexam user=replicator'
  PUBLICATION pub_node3
  WITH (origin = 'none', copy_data = false);
```

## Failover Behavior

1. **Single node fails**: The remaining two nodes continue operating as a bidirectional pair; no data loss for writes on surviving nodes
2. **Recovery**: When the failed node recovers, its subscriptions reconnect and replay missed changes from both peers
3. **No automatic failover needed**: Since all nodes are primaries, applications can be redirected to any surviving node immediately

## Pros

- Maximum redundancy — all nodes have complete data at all times
- Any node failure is transparent to the remaining cluster
- All nodes are writable — maximum write distribution
- Fastest convergence — each node receives data directly from every other node (no multi-hop)

## Cons

- Highest conflict potential (same row modified on multiple nodes simultaneously)
- Most replication traffic (6 subscription channels)
- DDL must be applied manually on all nodes
- Complex monitoring — 6 channels to track
- Conflict resolution requires careful application design (e.g., last-write-wins, partitioned writes)

## Expected Metrics

| Metric              | Target                    |
|---------------------|---------------------------|
| Replication Lag     | < 100ms between any pair  |
| RTO                 | ~ 0s (all nodes are primary) |
| RPO                 | < 5 MB per node           |
| Conflict Rate       | < 0.1% of transactions    |
