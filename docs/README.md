# Dokumentasi Konfigurasi dan Skema Pengujian

Dokumen ini dibuat khusus untuk folder `docs` berdasarkan konfigurasi aktual yang ada di codebase project ini (bukan asumsi).

Fokus utama:

- Konfigurasi end-to-end cluster: PostgreSQL HA, HAProxy, PgBouncer, TCExam (Nginx + PHP-FPM), monitoring.
- Konfigurasi performa penting: PHP worker, connection pool, timeout, dan routing read/write.
- Skema pengujian k6: cara kerja, alur request, endpoint yang dipakai, threshold, dan failover test.

---

## 1. Gambaran Arsitektur dan Alur Data

### 1.1 Node dan Peran

- `node1`, `node2`, `node3`:
    - PostgreSQL 17
    - Patroni
    - etcd
    - node_exporter
    - postgres_exporter
- `core`:
    - TCExam (Nginx + PHP-FPM)
    - HAProxy (DB load balancer)
    - PgBouncer (connection pooler)
    - node_exporter + haproxy_exporter
- `monitoring`:
    - Prometheus
    - Grafana
    - Pushgateway
    - Nginx reverse proxy monitoring

Referensi konfigurasi utama:

- `ansible/inventory/hosts.yml`
- `ansible/inventory/group_vars/all.yml`
- `ansible/inventory/group_vars/core_node.yml`
- `ansible/inventory/group_vars/db_nodes.yml`
- `ansible/inventory/group_vars/monitoring_node.yml`

### 1.2 Alur Koneksi Aplikasi ke Database

```text
Client HTTP
  -> Nginx (core:80)
    -> PHP-FPM socket
      -> TCExam DB layer
        -> (R/W wrapper)
          -> PgBouncer (127.0.0.1:6432)
            -> HAProxy write (127.0.0.1:5000) atau read (127.0.0.1:5001)
              -> PostgreSQL node1/2/3 (5432, dikontrol Patroni)
```

Routing query:

- Query read (SELECT/SHOW/DESCRIBE/EXPLAIN) diarahkan ke pool read (`tcexam_read`).
- Query write (INSERT/UPDATE/DELETE dll) diarahkan ke pool write (`tcexam_write`).

Referensi:

- `ansible/roles/tcexam/templates/tce_db_rw_wrapper.php.j2`
- `ansible/roles/tcexam/templates/tce_db_config.php.j2`
- `ansible/roles/pgbouncer/defaults/main.yml`
- `ansible/roles/loadbalancer/templates/haproxy.cfg.j2`

---

## 2. Konfigurasi Infrastruktur Inti

### 2.1 PostgreSQL, Patroni, dan etcd

Nilai penting (efektif dari `group_vars` + template Patroni):

- PostgreSQL:
    - version: `17`
    - port: `5432`
    - max_connections: `1000`
    - max_wal_senders: `10`
    - max_replication_slots: `10`
    - wal_keep_size: `512MB`
    - max_worker_processes: `10`
    - max_logical_replication_workers:
        - `10` untuk topology MM
        - `4` untuk topology MS (di template Patroni)

- Patroni:
    - rest API port: `8008`
    - request_queue_size: `64`
    - dcs bootstrap:
        - ttl: `30`
        - loop_wait: `10`
        - retry_timeout: `10`
        - maximum_lag_on_failover: `1048576`

- etcd:
    - client port: `2379`
    - peer port: `2380`
    - cluster token: `pgcluster-etcd`

Referensi:

- `ansible/inventory/group_vars/all.yml`
- `ansible/inventory/group_vars/db_nodes.yml`
- `ansible/roles/database_cluster/templates/patroni.yml.j2`
- `ansible/roles/database_cluster/templates/etcd.conf.yml.j2`

### 2.2 Topology Replikasi

- `ms-ring`:
    - Streaming replication cascade (primary -> replica tengah -> replica ujung)
    - `node3` diset `replicatefrom: node2`

- `ms-triangle`:
    - Streaming replication fan-out (2 replica langsung dari primary)

- `mm-ring`:
    - **pglogical** cascading relay ring: node1 -> node2 -> node3 -> node1
    - `forward_origins='{all}'` (3 subscription, 1 serial apply worker/node)

- `mm-triangle`:
    - **pglogical** full-mesh bidirectional (6 subscription, parallel apply)

MM memakai engine **pglogical** (PGDG apt, pure extension — bukan native logical
replication, bukan Spock/pgEdge). Konfigurasi kunci:

- `shared_preload_libraries='pglogical'`, `wal_level=logical` (mm-*)
- `pglogical.conflict_resolution='last_update_wins'` + `track_commit_timestamp=on`
- modulo sequence sharding untuk PK unik lintas node
- lihat `docs/adr/0001-pglogical-mm-engine.md` dan `0004-sequence-sharding-modulo.md`

Referensi:

- `ansible/roles/streaming_replication/tasks/main.yml` (ms-*)
- `ansible/roles/pglogical_replication/tasks/mm_ring.yml` (mm-ring)
- `ansible/roles/pglogical_replication/tasks/mm_triangle.yml` (mm-triangle)
- `ansible/roles/pglogical_replication/templates/` (provider/subscriber SQL, sequence sharding)

---

## 3. Konfigurasi Connection Pooling dan Load Balancing

### 3.1 HAProxy (Pool Read/Write ke PostgreSQL)

Port frontend:

- write: `5000` (ke primary)
- read: `5001` (ke replica/all nodes sesuai topology)
- stats: `7000`

Konfigurasi koneksi (efektif core node, `ansible/inventory/group_vars/core_node.yml`):

- `haproxy_maxconn: 4096`
- `haproxy_server_maxconn: 500` (per backend server)
- `timeout connect: 5000ms`
- `timeout client: 120000ms`
- `timeout server: 120000ms`
- `timeout queue: 10000ms`
- health check:
    - interval `3000ms`
    - fall `3`
    - rise `2`

Endpoint health check backend:

- topology MS:
    - write backend cek `/primary`
    - read backend cek `/replica`
- topology MM:
    - write/read backend cek `/health`

Referensi:

- `ansible/inventory/group_vars/core_node.yml`
- `ansible/roles/loadbalancer/templates/haproxy.cfg.j2`

### 3.2 PgBouncer (Connection Pool antara App dan HAProxy)

Konfigurasi utama:

- listen: `127.0.0.1:6432`
- pool_mode: `session` untuk mm-\*, `transaction` untuk ms-\* (override di `core_node.yml`)
- max_client_conn: `2000`
- default_pool_size: `250`
- min_pool_size: `50`
- reserve_pool_size: `100`
- reserve_pool_timeout: `5`
- query_wait_timeout: `120`

Mapping database alias:

- `tcexam_write` -> HAProxy write port `5000`
- `tcexam_read` -> HAProxy read port `5001`
- `tcexam` -> fallback write `5000`

Arti praktis:

- PHP-FPM tidak membuka koneksi PostgreSQL dedicated per worker secara langsung.
- PgBouncer menahan jumlah koneksi backend PostgreSQL tetap terkendali.

Referensi:

- `ansible/roles/pgbouncer/defaults/main.yml`
- `ansible/roles/pgbouncer/templates/pgbouncer.ini.j2`
- `ansible/roles/pgbouncer/tasks/main.yml`

---

## 4. Konfigurasi Aplikasi TCExam (Nginx, PHP-FPM, Session, DB)

### 4.1 Nginx

Nilai tuning:

- `PHP version` yang dipakai role: `8.2`
- `worker_processes auto`
- `worker_connections 4096`
- FastCGI timeout mengikuti `max_execution_time` PHP (`60s`)

Reverse proxy juga disiapkan untuk:

- `/grafana/`
- `/prometheus/`
- `/haproxy/`

Referensi:

- `ansible/roles/tcexam/templates/tcexam_nginx.conf.j2`
- `ansible/roles/tcexam/tasks/main.yml`

### 4.2 PHP-FPM Worker Pool

Pool mode yang dipakai: `dynamic`

Parameter worker:

- `pm.max_children = 96`
- `pm.start_servers = 32`
- `pm.min_spare_servers = 16`
- `pm.max_spare_servers = 48`
- `pm.max_requests = 10000`
- `pm.process_idle_timeout = 30s`
- `listen.backlog = 4096`

Makna:

- Worker bisa scale naik/turun sesuai beban.
- Backlog tinggi membantu mengurangi 502 saat burst.

Referensi:

- `ansible/roles/tcexam/defaults/main.yml`
- `ansible/roles/tcexam/templates/php_fpm_pool.conf.j2`

### 4.3 PHP Performance dan Session

Parameter PHP penting:

- `memory_limit = 256M`
- `max_execution_time = 60`
- OPcache aktif (`memory_consumption = 256`)

Session store:

- Redis lokal (`127.0.0.1:6379`)
- Menghindari file-session lock yang menyebabkan serialisasi request saat high concurrency.

Referensi:

- `ansible/roles/tcexam/templates/php_performance.ini.j2`
- `ansible/roles/tcexam/tasks/main.yml`

### 4.4 Patch Performance Khusus Test

Pada `tcexam_security_mode: none`, role melakukan patch optimasi untuk lingkungan load test:

- bcrypt cost diturunkan (`4`)
- beberapa operasi session/CSRF dipermudah untuk menghindari bottleneck CPU
- UPSERT session write (mengganti pola SELECT + INSERT/UPDATE)
- `SET synchronous_commit=off` pada koneksi DB TCExam

Referensi:

- `ansible/roles/tcexam/defaults/main.yml`
- `ansible/roles/tcexam/tasks/main.yml`

---

## 5. Monitoring Stack

Komponen monitoring berada di node terpisah (`monitoring`) untuk isolasi resource.

Prometheus:

- scrape interval: `15s`
- evaluation interval: `15s`
- retention: `30d`

Scrape job utama:

- `node_exporter`
- `postgres_exporter`
- `patroni` (`/metrics`)
- `pushgateway`

Core node mendorong metric ke Pushgateway via cron script (`push_metrics.sh`) karena desain firewall/network.

Referensi:

- `ansible/roles/monitoring_stack/defaults/main.yml`
- `ansible/roles/monitoring_stack/templates/prometheus.yml.j2`
- `ansible/roles/loadbalancer/templates/push_metrics.sh.j2`

---

## 6. Skema Pengujian k6

### 6.1 Jawaban Singkat: k6 di project ini seperti Playwright atau API route?

Tidak seperti Playwright.

Yang dilakukan k6 di repo ini:

- Bukan browser automation (tidak menjalankan browser engine, tidak klik tombol UI via DOM event).
- Berjalan di level HTTP protocol.
- Tetapi alurnya tetap meniru journey user TCExam dengan memanggil endpoint PHP yang sama seperti saat user submit form di browser.

Jadi ini modelnya:

- Bukan UI automation visual.
- Bukan juga pure REST API modern.
- Ini simulasi traffic form-based web app lewat endpoint route PHP.

Referensi:

- `k6/helpers/auth.js`
- `k6/helpers/exam.js`

### 6.2 Endpoint dan Metode yang Dipakai k6

Endpoint utama:

- Login: `POST /public/code/index.php`
- List exam: `GET /public/code/index.php`
- Start/fetch exam: `GET /public/code/tce_test_execute.php?testid=N`
- Submit jawaban: `POST /public/code/tce_test_execute.php`
- Terminasi test: `POST /public/code/tce_test_execute.php` (2 langkah: `terminatetest`, lalu `forceterminate`)

k6 mem-parse HTML response untuk mengambil hidden field/form state seperti:

- `testlogid`
- `answpos`
- `nextquestionid`
- `prevquestionid`

Referensi:

- `k6/config/env.js`
- `k6/helpers/exam.js`

### 6.3 Workflow VU

#### Exam Workflow

Alur utama yang dipakai semua scenario:

- Login user deterministik (berdasarkan VU ID dari pool 2200 pre-seeded student)
- List exam
- Start exam (dengan retry)
- Submit jawaban dalam loop sampai habis atau error
- End exam
- Logout

Referensi:

- `k6/workflows/exam_workflow.js`

### 6.4 Scenario k6 dan Durasi

- `smoke`:
    - 30s ramp up ke 50 VU
    - 2m sustain 50 VU
    - 30s ramp down
    - Durasi tetap (~3m)

- `baseline`:
    - Durasi configurable via `DURATION` (default 60m, min 5, max 120)
    - VUs configurable (100-1000, default 1000)
    - Ramp-up + sustained + ramp-down dihitung otomatis

- `failover`:
    - Durasi configurable via `DURATION` (default 60m)
    - VUs configurable (min 50, default 1000)
    - Auto-inject failure pada `INJECT_AT` (default: DURATION/3)
    - Untuk DURATION ≤ 10m: threshold lebih longgar (menggantikan failover-smoke)

- `stress`:
    - Durasi configurable via `DURATION` (default 60m)
    - 7 stages: VU 0 → 500 → 1000 → 1500 → 2000 → 2500 → 0
    - Durasi per stage = DURATION / 7

Referensi:

- `k6/scenarios/smoke.js`
- `k6/scenarios/baseline.js`
- `k6/scenarios/failover.js`
- `k6/scenarios/stress.js`

### 6.5 Metrics dan Threshold

Custom metrics yang dikumpulkan:

- latency: `read_latency`, `write_latency`, `login_latency`
- rate: `error_rate`, `read_success_rate`, `write_success_rate`
- counter: `total_reads`, `total_writes`, `failed_requests`
- gauge/trend: `active_sessions`, `user_owner_node`

Threshold global inti:

- `http_req_duration p(95) < 1000`
- `http_req_failed rate < 0.005`
- `error_rate rate < 0.005`
- plus threshold khusus per scenario

Catatan TPS:

- threshold TPS tidak ditegakkan langsung oleh mekanisme threshold k6.
- evaluasi TPS dilakukan dari metrik `http_reqs` pada tahap analisis/reporting.

Referensi:

- `k6/helpers/metrics.js`
- `k6/thresholds.js`
- `scripts/reporting/analyzers/throughput_analyzer.py`

### 6.6 Failover Test

Komponen failover:

- `auto_inject.sh`: stop Patroni di node target, auto-detect primary, monitor recovery, record RTO
- `verify_consistency.py`: cek row count + checksum antar node pasca failover

Referensi:

- `scripts/failover/auto_inject.sh`
- `scripts/failover/verify_consistency.py`

---

## 7. Output Hasil Pengujian

Output default dari runner k6:

- Lokasi: `docs/results/<scenario>/`
- Format file: `<topology>_<timestamp>.json`
- Isi: line-delimited JSON event stream dari `k6 --out json`

Referensi:

- `k6/run.sh`
- contoh aktual: `docs/results/smoke/ms-ring_20260409_085130.json`

---

## 8. Command Operasional Cepat

Deploy dan verifikasi:

```bash
make deploy TOPOLOGY=ms-ring
make verify TOPOLOGY=ms-ring
```

Run test:

```bash
make test TOPOLOGY=ms-ring SCENARIO=smoke
make test TOPOLOGY=ms-ring SCENARIO=baseline VUS=500 DURATION=10
make test TOPOLOGY=ms-ring SCENARIO=failover VUS=100 DURATION=10 INJECT_AT=4
make test TOPOLOGY=ms-ring SCENARIO=stress DURATION=20
```

Failover helper:

```bash
make failover-inject
make failover-monitor
make consistency-check
```

Referensi:

- `Makefile`

---

## 9. Catatan Penting Berdasarkan Kondisi Kode Saat Ini

1. Role PgBouncer tersedia dan dipakai di `deploy_app.yml` / `site.yml`, tetapi tidak dipanggil eksplisit di `deploy.yml` utama.
    - Jika memakai `make deploy` (yang mengarah ke `deploy.yml`), pastikan strategi deploy Anda memang sudah meng-cover kebutuhan PgBouncer.

2. Semua scenario k6 mendukung konfigurasi durasi via parameter `DURATION` (kecuali smoke yang tetap ~3 menit).
    - Gunakan `make test SCENARIO=<name> DURATION=<menit>` untuk mengatur durasi test.

3. Beberapa role lama di `ansible.backup/` berisi struktur historis.
    - Struktur aktif yang dipakai saat ini adalah folder `ansible/`.
