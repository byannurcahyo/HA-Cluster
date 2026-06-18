# Switching Topologies

## Overview

The `switch` target reconfigures the PostgreSQL cluster from one topology to another without a full teardown. It handles replication reconfiguration, Patroni scope changes, and HAProxy backend updates.

## Prerequisites

- The cluster must be deployed and healthy (`make verify` passes)
- All nodes must be reachable (`make ping`)
- Back up any important test data before switching (results may be lost during reconfiguration)

## Switching Procedure

### Step 1: Check Current Topology

```bash
make status
```

Confirm the current topology and that all nodes are healthy.

### Step 2: Execute the Switch

```bash
make switch TOPOLOGY=ms-triangle
```

Available topologies:
- `ms-ring` — Master-Slave Ring (cascading replication)
- `ms-triangle` — Master-Slave Triangle (direct replication)
- `mm-ring` — Master-Master Ring (pglogical cascading relay ring)
- `mm-triangle` — Master-Master Triangle (pglogical full-mesh)

### Step 3: Verify the New Topology

```bash
make verify TOPOLOGY=ms-triangle
```

### Step 4: Re-seed Data (if needed)

If switching between master-slave and master-master topologies, the replication method changes (physical streaming to pglogical), which may require re-seeding:

```bash
make seed TOPOLOGY=ms-triangle
```

## What Happens During a Switch

1. **Stop replication**: Existing replication slots/subscriptions are removed
2. **Reconfigure Patroni**: Patroni configuration files are updated for the new topology
3. **Restart services**: Patroni and PostgreSQL are restarted with new configuration
4. **Set up replication**: New replication channels are established
5. **Update HAProxy**: Backend configuration is updated if needed
6. **Health check**: Automated verification runs at the end

## Important Notes

- Switching from `ms-*` to `mm-*` topologies involves converting from physical (streaming) to pglogical replication, which requires a full data resync
- Switching within the same replication type (e.g., `ms-ring` to `ms-triangle`) is faster and does not require data resync
- The `reset` target can be used for a clean start if the switch encounters issues:
  ```bash
  make reset TOPOLOGY=mm-ring
  ```

## Rollback

If the switch fails mid-way:

```bash
make reset TOPOLOGY=<previous-topology>
make deploy TOPOLOGY=<previous-topology>
```
