# Referensi Konfigurasi (`docs/config/`)

Folder ini adalah **referensi konfigurasi tunggal** untuk laporan/skripsi: untuk
setiap parameter penting dijawab tiga hal — **apa nilainya**, **di file mana
(path:baris)**, dan **kenapa** nilai itu dipilih. Semua angka di sini **diambil
langsung dari source code** (template Jinja2, `group_vars`, defaults role, file k6),
bukan asumsi.

## Cara Membaca

- Setiap dokumen berisi satu/lebih **tabel**: `Parameter → Nilai → File sumber (path:baris) → Alasan`.
- Path bersifat **relatif terhadap root repo** (`HA-Cluster/`).
- Kolom **Nilai** menampilkan nilai _efektif_. Karena banyak nilai bergantung
  topologi, sel sering memuat **dua cabang** (mm vs ms).
- **Precedence Ansible**: bila satu variabel didefinisikan di banyak tempat,
  yang berlaku adalah (dari rendah ke tinggi): `role/defaults` → `group_vars` →
  `host_vars` → `-e` CLI. Jadi **`group_vars` mengalahkan `role/defaults`**.
  Contoh paling penting: `pgbouncer_pool_mode` di `pgbouncer/defaults/main.yml`
  bernilai `transaction`, tetapi `group_vars/core_node.yml` meng-override menjadi
  `session` untuk topologi mm-\* → **nilai efektif MM = `session`** (lihat
  [pgbouncer.md](pgbouncer.md)).

## Variabel Topologi

| Token         | Arti                        | Replikasi                                    |
| ------------- | --------------------------- | -------------------------------------------- |
| `ms-ring`     | Master-Slave, cascade       | Streaming (fisik/WAL), node3 ← node2         |
| `ms-triangle` | Master-Slave, fan-out       | Streaming (fisik/WAL), node2 & node3 ← node1 |
| `mm-ring`     | Multi-Master, cascade relay | pglogical active-active, relay 2-hop         |
| `mm-triangle` | Multi-Master, full-mesh     | pglogical active-active, mesh 1-hop          |

MM (`mm-*`) memakai **pglogical** (PGDG apt, _pure extension_, tanpa patch PG)
dengan conflict resolution `last_update_wins`. Engine ini berbeda dari Spock/pgEdge
(butuh PG di-patch dari source). Role `logical_replication` (native logical
replication) **sudah dihapus** dan digantikan `pglogical_replication`.

## Daftar Dokumen

| File                                           | Komponen                                       | Sumber utama                                                        |
| ---------------------------------------------- | ---------------------------------------------- | ------------------------------------------------------------------- |
| [postgresql-patroni.md](postgresql-patroni.md) | PostgreSQL 17 + Patroni + etcd                 | `patroni.yml.j2`, `etcd.conf.yml.j2`, `group_vars/db_nodes.yml`     |
| [haproxy.md](haproxy.md)                       | HAProxy (DB load balancer)                     | `haproxy.cfg.j2`, `group_vars/core_node.yml`                        |
| [pgbouncer.md](pgbouncer.md)                   | PgBouncer (connection pooler)                  | `pgbouncer/defaults/main.yml`, `group_vars/core_node.yml`           |
| [php-fpm-nginx.md](php-fpm-nginx.md)           | TCExam (Nginx + PHP-FPM + Redis + R/W wrapper) | `tcexam/{defaults,templates}`                                       |
| [pglogical-topology.md](pglogical-topology.md) | pglogical multi-master (mm-\*)                 | `pglogical_replication/{defaults,tasks,templates}`                  |
| [k6-load-test.md](k6-load-test.md)             | Skenario beban k6 + threshold                  | `k6/config/env.js`, `k6/scenarios/*`, `k6/thresholds.js`            |
| [monitoring.md](monitoring.md)                 | Prometheus + Pushgateway + Grafana             | `monitoring_stack/templates/prometheus.yml.j2`, `defaults/main.yml` |

## Topologi dan Hubungan Antar-Komponen (ringkas)

Jalur request: `k6 → Nginx (core) → PHP-FPM → R/W wrapper → PgBouncer → HAProxy → PostgreSQL`.

- **PostgreSQL/Patroni** menentukan _engine_ replikasi (`wal_level` logical untuk mm-_,
  `replica` untuk ms-_) dan kebijakan commit (`synchronous_commit=off` untuk mm-\*).
- **pglogical** hanya aktif di mm-* dan menentukan *wiring\* (mesh vs ring relay).
- **HAProxy** menyebar write: `roundrobin` ke semua primary HANYA pada MM multi-writer;
  single-writer mem-`backup` node non-writer.
- **PgBouncer** menjaga jumlah koneksi backend; pool mode `session` (MM) vs `transaction` (MS).
- **PHP/Nginx/Redis** = sisi aplikasi; R/W wrapper merutekan baca tabel kritikal ke
  write-pool agar read-after-write aman.
- **k6** membebani sistem; threshold seragam ketat → mm-ring boleh GAGAL (itu hasil
  perbandingan topologi, bukan regresi).
- **Monitoring** meng-scrape DB node langsung + core via Pushgateway.
