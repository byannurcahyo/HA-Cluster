# Master-Master Ring Topology (`mm-ring`)

## Overview

Active-active multi-master menggunakan **pglogical** dengan wiring **cascading
ring**: tiap node subscribe dari satu pendahulu dan **me-relay** changeset ke
node berikutnya, sehingga write menjalar mengelilingi ring:

```
Write node1 → node2 → node3 → (kembali ke node1, di-drop oleh origin-tracking)
```

Semua node menerima write (active-active). Konflik diselesaikan otomatis oleh pglogical
(`last_update_wins`). Loop dicegah karena pglogical melacak origin tiap perubahan —
node asal tidak meng-apply ulang perubahannya sendiri yang kembali mengelilingi ring.

> Catatan: implementasi lama memakai native PostgreSQL logical replication dengan
> `origin='any'` yang menyebabkan loop tak-terhingga pada ring. pglogical dengan
> `forward_origins='{all}'` menggantikannya — relay changeset mengelilingi ring
> dengan aman karena origin-tracking mencegah node asal meng-apply ulang.
> Lihat `../adr/0001-pglogical-mm-engine.md` untuk rasional pemilihan engine.

## Diagram

```
  node1 ──(sub, forward_origins relay)──► node2
  node2 ──(sub, forward_origins relay)──► node3
  node3 ──(sub, forward_origins relay)──► node1   (menutup ring)

  Setiap node: PRIMARY (Patroni scope sendiri) + pglogical node
```

## Replication Details

| Property         | Value                                      |
|------------------|---------------------------------------------|
| Engine           | pglogical (PGDG apt, pure extension)       |
| Mode             | Asynchronous, active-active                |
| Wiring           | Cascading ring (3 subscription, satu arah, dengan relay) |
| Loop prevention  | Origin-tracking pglogical (`forward_origins='{all}'`) |
| Conflict resol.  | `pglogical.conflict_resolution = 'last_update_wins'` |
|                  | (butuh `track_commit_timestamp = on`)      |
| Sequences        | Modulo sequence sharding (ID disjoint per node, unik global) |
| Repl. set        | `default` (semua tabel `public`)           |

## Patroni & Routing

- **Per-node scope**: tiap node = Patroni scope sendiri (`pgcluster-node1/2/3`),
  beroperasi sebagai primary independen. pglogical berjalan di atasnya.
- **Trade-off HA**: karena tiap logical node adalah Patroni 1-node tanpa standby,
  TIDAK ada failover/promote intra-node. Ketahanan berasal dari active-active
  (aplikasi bisa diarahkan ke node lain), bukan dari promote Patroni.
- **HAProxy**: write backend `balance roundrobin` ke SEMUA node (tanpa `stick on
  src`), `/health` check. Read backend roundrobin.
- **PgBouncer**: pool mode `transaction` (agar roundrobin menyebar write per-transaksi).

## Failover Behavior

1. **Satu node gagal**: dua node tersisa tetap menerima write; relay ring terputus
   pada node yang gagal. Aplikasi diarahkan ke node sehat (roundrobin HAProxy
   otomatis menandai node down).
2. **Recovery**: saat node pulih, subscription pglogical resume & catch-up; jalankan
   `make verify`/resync bila perlu.

## Pros / Cons

**Pros:** active-active sejati; beban write tersebar; conflict resolution otomatis.
**Cons:** propagasi multi-hop → lag ke node terjauh lebih tinggi dari triangle;
tanpa HA intra-node; DDL tidak otomatis direplikasi (kelola via seeder/deploy).

## Verifikasi

```bash
PG_PASSWORD=*** python scripts/failover/verify_multiwriter.py --topology mm-ring
```
Membuktikan: tiap node menerima write & konvergen, serta `last_update_wins` saat konflik.
