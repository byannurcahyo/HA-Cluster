# Master-Master Triangle Topology (`mm-triangle`)

## Overview

Active-active multi-master menggunakan **pglogical** dengan wiring **full-mesh**:
setiap node subscribe LANGSUNG dari dua node lain (6 subscription,
`forward_origins='{}'`).
Write di node mana pun langsung masuk ke dua node lainnya:

```
Write node1 → langsung node2 & node3
Write node2 → langsung node1 & node3
Write node3 → langsung node1 & node2
```

Semua node menerima write (active-active). Konflik diselesaikan otomatis oleh pglogical
(`last_update_wins`). Karena setiap node menerima langsung dari sumber, tidak perlu
relay (`forward_origins='{}'`) — ini mencegah duplicate-apply.

> Catatan: implementasi lama memakai native PostgreSQL logical replication dengan
> `origin='any'` pada mode multi-writer, yang menyebabkan duplicate-apply/loop pada
> full-mesh. pglogical menggantikannya dengan model multi-master yang benar.
> Lihat `../adr/0001-pglogical-mm-engine.md` untuk rasional pemilihan engine.

## Diagram

```
            node1 (PRIMARY + pglogical node)
           ◄────────►        ◄────────►
       node2 ◄──────────────► node3
  (6 subscription: tiap node subscribe dari 2 node lain, forward_origins='{}')
```

## Replication Details

| Property         | Value                                      |
|------------------|---------------------------------------------|
| Engine           | pglogical (PGDG apt, pure extension)       |
| Mode             | Asynchronous, active-active                |
| Wiring           | Full-mesh (6 subscription, 2 per node, tanpa relay) |
| forward_origins  | `'{}'` (terima hanya dari provider langsung) |
| Conflict resol.  | `pglogical.conflict_resolution = 'last_update_wins'` |
|                  | (butuh `track_commit_timestamp = on`)      |
| Sequences        | Modulo sequence sharding (ID disjoint per node, unik global) |
| Repl. set        | `default` (semua tabel `public`)           |

## Patroni & Routing

- **Per-node scope**: tiap node = Patroni scope sendiri (`pgcluster-node1/2/3`),
  primary independen; pglogical berjalan di atasnya.
- **Trade-off HA**: tiap logical node adalah Patroni 1-node tanpa standby → tidak
  ada failover/promote intra-node. Ketahanan dari active-active.
- **HAProxy**: write backend `balance roundrobin` ke SEMUA node (tanpa `stick on src`).
- **PgBouncer**: pool mode `transaction`.

## Failover Behavior

1. **Satu node gagal**: dua node tersisa tetap full-mesh aktif; write berlanjut tanpa
   gangguan, HAProxy mengarahkan ke node sehat.
2. **Recovery**: subscription pglogical reconnect & replay dari kedua peer.

## Pros / Cons

**Pros:** active-active sejati; konvergensi tercepat (langsung, tanpa multi-hop);
redundansi maksimal; conflict resolution otomatis.
**Cons:** trafik replikasi terbanyak (6 channel); tanpa HA intra-node; DDL tidak
otomatis direplikasi.

## Verifikasi

```bash
PG_PASSWORD=*** python scripts/failover/verify_multiwriter.py --topology mm-triangle
```
Membuktikan: tiap node menerima write & konvergen langsung, serta `last_update_wins` saat konflik.
