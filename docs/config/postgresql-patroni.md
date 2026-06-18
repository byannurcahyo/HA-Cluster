# PostgreSQL 17 + Patroni + etcd

PostgreSQL berjalan di 3 DB node (node1/2/3, masing-masing 2 vCPU / 4 GB) dikelola
**Patroni** (HA manager) dengan **etcd** sebagai DCS (distributed config store).
Konfigurasi PostgreSQL ditulis Patroni dari `patroni.yml.j2`, yang menarik nilai dari
`group_vars/db_nodes.yml` dan `group_vars/all.yml`. **Kunci topologi**: untuk mm-_
PostgreSQL dijalankan dalam mode `wal_level=logical` + `shared_preload_libraries='pglogical'`
agar bisa active-active; untuk ms-_ dalam mode `wal_level=replica` (streaming fisik
klasik dengan Patroni synchronous_mode).

Catatan: pada mm-_, scope Patroni dibuat **per-node** (`pgcluster-node1/2/3`) sehingga
tiap node adalah primary independen 1-node (tanpa standby/promote intra-node); pada ms-_
semua node berbagi satu scope `pgcluster` dengan satu primary + replica.

## 1. Parameter PostgreSQL Inti (per-topologi)

| Parameter                           | Nilai                               | File sumber (path:baris)                                                                        | Alasan                                                                                                                                                        |
| ----------------------------------- | ----------------------------------- | ----------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `wal_level`                         | `logical` (mm-_) / `replica` (ms-_) | `ansible/roles/database_cluster/templates/patroni.yml.j2:43` (juga `group_vars/db_nodes.yml:8`) | logical decoding wajib untuk pglogical; replica cukup untuk streaming fisik ms-\*                                                                             |
| `shared_preload_libraries`          | `'pglogical'` (HANYA mm-\*)         | `patroni.yml.j2:49`                                                                             | memuat engine pglogical; tidak dimuat di ms-\* (overhead nol)                                                                                                 |
| `track_commit_timestamp`            | `on` (mm-_) / `off` (ms-_)          | `patroni.yml.j2:62` (juga `group_vars/db_nodes.yml:14`)                                         | syarat `last_update_wins` (butuh timestamp commit); tak perlu di ms-\*                                                                                        |
| `synchronous_commit`                | `off` (mm-_) / `on` (ms-_)          | `patroni.yml.j2:86` (juga `group_vars/db_nodes.yml:26`)                                         | mm-_ async by design → kurangi latensi write; ms-_ aman sync (streaming lag ~ms)                                                                              |
| `wal_writer_delay`                  | `10ms` (HANYA mm-\*)                | `patroni.yml.j2:94`                                                                             | `synchronous_commit=off` menahan flush sampai delay default 200ms → propagasi logical ~200ms/hop dan berlipat di ring; 10ms memangkas window read-after-write |
| `pglogical.conflict_resolution`     | `'last_update_wins'` (HANYA mm-\*)  | `patroni.yml.j2:103`                                                                            | resolusi konflik active-active: versi dengan commit-timestamp terbaru menang                                                                                  |
| `max_logical_replication_workers`   | `10` (mm-_) / `4` (ms-_)            | `patroni.yml.j2:57`                                                                             | mm-_ butuh banyak apply worker (mesh = 6 sub); ms-_ minimal                                                                                                   |
| `max_sync_workers_per_subscription` | `4`                                 | `patroni.yml.j2:59`                                                                             | paralelisme initial sync tiap subscription pglogical                                                                                                          |
| `max_worker_processes`              | `10` (mm-_) / `4` (ms-_)            | `patroni.yml.j2:56` ← `group_vars/db_nodes.yml:42`                                              | menampung background worker pglogical pada mm-\*                                                                                                              |
| `logical_decoding_work_mem`         | `128MB`                             | `patroni.yml.j2:60`                                                                             | buffer decode logical agar tidak sering spill ke disk                                                                                                         |

## 2. Parameter Performa & Resource (2 vCPU / 4 GB)

| Parameter                          | Nilai          | File sumber (path:baris)                                    | Alasan                                                                   |
| ---------------------------------- | -------------- | ----------------------------------------------------------- | ------------------------------------------------------------------------ |
| `shared_buffers`                   | `1GB`          | `group_vars/db_nodes.yml:23` (dirender `patroni.yml.j2:68`) | ~25% RAM 4 GB                                                            |
| `effective_cache_size`             | `3GB`          | `group_vars/db_nodes.yml:25` (`patroni.yml.j2:70`)          | ~75% RAM → planner estimasi cache OS                                     |
| `work_mem`                         | `4MB`          | `group_vars/db_nodes.yml:24` (`patroni.yml.j2:69`)          | diturunkan dari 16MB; banyak koneksi × work_mem harus muat di 4 GB       |
| `random_page_cost`                 | `1.1`          | `patroni.yml.j2:71`                                         | mendekati SSD (random ≈ sequential) → dorong index scan                  |
| `effective_io_concurrency`         | `200`          | `patroni.yml.j2:72`                                         | profil SSD/NVMe                                                          |
| `wal_compression`                  | `zstd` (PG≥17) | `group_vars/db_nodes.yml:39` (`patroni.yml.j2:77`)          | kompres WAL → kurangi I/O & bandwidth replikasi                          |
| `wal_buffers`                      | `64MB`         | `group_vars/db_nodes.yml:30` (`patroni.yml.j2:78`)          | buffer WAL besar untuk burst write                                       |
| `max_wal_size`                     | `2GB`          | `group_vars/db_nodes.yml:33` (`patroni.yml.j2:81`)          | longgarkan jarak checkpoint saat beban tulis                             |
| `min_wal_size`                     | `512MB`        | `group_vars/db_nodes.yml:34` (`patroni.yml.j2:82`)          | jaga sebagian WAL siap pakai (kurangi recycle)                           |
| `checkpoint_timeout`               | `10min`        | `group_vars/db_nodes.yml:35` (`patroni.yml.j2:83`)          | spread checkpoint agar tak spike I/O                                     |
| `checkpoint_completion_target`     | `0.9`          | `patroni.yml.j2:73`                                         | sebar penulisan checkpoint sepanjang interval                            |
| `maintenance_work_mem`             | `256MB`        | `group_vars/db_nodes.yml:31` (`patroni.yml.j2:79`)          | percepat VACUUM/CREATE INDEX                                             |
| `autovacuum_work_mem`              | `128MB`        | `group_vars/db_nodes.yml:32` (`patroni.yml.j2:80`)          | memori khusus autovacuum                                                 |
| `hot_standby_feedback`             | `on`           | `group_vars/db_nodes.yml:36` (`patroni.yml.j2:84`)          | cegah konflik replay membatalkan query di replica (ms-\*)                |
| `jit`                              | `off`          | `patroni.yml.j2:76` (juga `group_vars/db_nodes.yml:28`)     | query TCExam sederhana; overhead JIT > manfaat                           |
| `max_parallel_workers`             | `2`            | `patroni.yml.j2:75`                                         | terbatas karena hanya 2 vCPU                                             |
| `max_parallel_workers_per_gather`  | `1`            | `patroni.yml.j2:74`                                         | hindari oversubscription core                                            |
| `max_parallel_maintenance_workers` | `1`            | `group_vars/db_nodes.yml:37` (`patroni.yml.j2:85`)          | batasi paralelisme maintenance di 2 vCPU                                 |
| `huge_pages`                       | `try`          | `patroni.yml.j2:147`                                        | pakai hugepages bila tersedia (512 dialokasikan, lihat sysctl)           |
| `max_connections`                  | `400`          | `group_vars/all.yml:62` (`patroni.yml.j2:52`)               | PgBouncer membatasi koneksi nyata ~250; 400 = headroom monitoring/sistem |
| `max_wal_senders`                  | `10`           | `patroni.yml.j2:53`                                         | cukup untuk replika + slot pglogical                                     |
| `max_replication_slots`            | `10`           | `patroni.yml.j2:54`                                         | slot streaming + slot pglogical                                          |
| `wal_keep_size`                    | `512MB`        | `patroni.yml.j2:55`                                         | retensi WAL agar replica/peer bisa catch-up                              |
| `wal_log_hints`                    | `on`           | `patroni.yml.j2:64`                                         | wajib untuk `pg_rewind`                                                  |

Catatan sysctl pendukung di host DB: `vm.nr_hugepages: 512`, `vm.min_free_kbytes: 262144`
(`group_vars/all.yml:167-169`) — mendukung `huge_pages: try`.

## 3. Patroni (DCS bootstrap, REST, mode sync)

| Parameter                   | Nilai                                          | File sumber (path:baris)                                      | Alasan                                                          |
| --------------------------- | ---------------------------------------------- | ------------------------------------------------------------- | --------------------------------------------------------------- |
| `scope`                     | `pgcluster-<host>` (mm-_) / `pgcluster` (ms-_) | `patroni.yml.j2:11` ← `patroni_scope` `group_vars/all.yml:77` | mm-_ = scope per-node (primary independen); ms-_ = satu cluster |
| `ttl`                       | `30`                                           | `patroni.yml.j2:27`                                           | TTL leader lock di DCS                                          |
| `loop_wait`                 | `10`                                           | `patroni.yml.j2:28`                                           | interval loop HA Patroni                                        |
| `retry_timeout`             | `10`                                           | `patroni.yml.j2:29`                                           | timeout retry operasi DCS/PG                                    |
| `maximum_lag_on_failover`   | `1048576` (1 MB)                               | `patroni.yml.j2:30`                                           | batas lag agar replica boleh dipromosikan                       |
| `synchronous_mode`          | `true` (HANYA ms-\*)                           | `patroni.yml.j2:32`                                           | ms-_ pakai 1 sync standby (kurangi RPO); mm-_ tidak (async)     |
| `synchronous_node_count`    | `1` (ms-\*)                                    | `patroni.yml.j2:34`                                           | satu standby sinkron                                            |
| `failsafe_mode`             | `true`                                         | `patroni.yml.j2:37`                                           | cegah split-brain saat DCS tak terjangkau                       |
| `primary_start_timeout`     | `120`                                          | `patroni.yml.j2:38`                                           | tenggang start primary sebelum dianggap gagal                   |
| `use_pg_rewind`             | `true`                                         | `patroni.yml.j2:40,148`                                       | rebuild eks-primary cepat tanpa basebackup penuh                |
| `use_slots`                 | `true`                                         | `patroni.yml.j2:41`                                           | slot replikasi agar WAL tak dibuang prematur                    |
| REST API port               | `8008`                                         | `group_vars/all.yml:68` (`patroni.yml.j2:17`)                 | health check HAProxy & metrics Prometheus                       |
| `request_queue_size`        | `64`                                           | `patroni.yml.j2:19` ← `database_cluster/defaults/main.yml:51` | backlog burst health-check (6 req/s/node)                       |
| `node3` tag `replicatefrom` | `node2` (HANYA ms-ring)                        | `patroni.yml.j2:151-156`                                      | cascade: node3 mereplikasi dari node2, bukan primary            |

## 4. etcd (DCS)

etcd berjalan di 3 DB node sebagai cluster quorum. Patroni menyimpan state leader/config
di sini. Banyak nilai memakai filter `default(...)` di template (tak ada override eksplisit),
jadi nilai efektif = default tersebut.

| Parameter                   | Nilai                        | File sumber (path:baris)                          | Alasan                                  |
| --------------------------- | ---------------------------- | ------------------------------------------------- | --------------------------------------- |
| versi etcd                  | `3.5.17`                     | `database_cluster/defaults/main.yml:23`           | versi stabil terpasang                  |
| client port                 | `2379`                       | `group_vars/all.yml:83` (`etcd.conf.yml.j2:6-7`)  | komunikasi client (Patroni→etcd)        |
| peer port                   | `2380`                       | `group_vars/all.yml:84` (`etcd.conf.yml.j2:9-10`) | komunikasi antar-anggota etcd           |
| `initial-cluster-token`     | `pgcluster-etcd`             | `group_vars/all.yml:85` (`etcd.conf.yml.j2:13`)   | identitas cluster (cegah cross-join)    |
| `heartbeat-interval`        | `100` (ms, default)          | `etcd.conf.yml.j2:16`                             | detak antar anggota                     |
| `election-timeout`          | `1000` (ms, default)         | `etcd.conf.yml.j2:17`                             | timeout pemilihan leader etcd           |
| `auto-compaction-mode`      | `periodic`                   | `etcd.conf.yml.j2:18`                             | kompaksi histori berkala                |
| `auto-compaction-retention` | `1h`                         | `etcd.conf.yml.j2:19`                             | simpan 1 jam revisi                     |
| `snapshot-count`            | `10000` (default)            | `etcd.conf.yml.j2:20`                             | snapshot tiap 10k transaksi             |
| `quota-backend-bytes`       | `2147483648` (2 GB, default) | `etcd.conf.yml.j2:21`                             | batas ukuran backend (cegah membengkak) |

## Keterkaitan dengan Topologi

- **ms-ring/ms-triangle**: `wal_level=replica`, `synchronous_mode=true` (1 sync standby),
  satu scope. Perbedaan ms-ring vs ms-triangle hanya pada tag `replicatefrom` node3
  (cascade vs fan-out). `synchronous_commit=on` → konsisten kuat.
- **mm-ring/mm-triangle**: `wal_level=logical`, `shared_preload_libraries='pglogical'`,
  `track_commit_timestamp=on`, `synchronous_commit=off`, `wal_writer_delay=10ms`,
  scope per-node. Engine pglogical + `last_update_wins`. Wiring (mesh vs ring relay)
  diatur role `pglogical_replication` — lihat [pglogical-topology.md](pglogical-topology.md).
