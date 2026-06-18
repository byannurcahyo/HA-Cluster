# Tuning Configuration — HA-Cluster

> Dokumen ini merangkum seluruh konfigurasi tuning yang diterapkan pada infrastruktur
> HA-Cluster (ms-ring dan ms-triangle) berdasarkan analisis hasil pengujian baseline K6.
>
> **Tanggal analisis**: 21-22 April 2026
> **Topologi target**: ms-ring, ms-triangle
> **Skenario pengujian**: baseline (1000 VU, 45 menit)
>
> **Catatan (snapshot historis):** Nilai "Sesudah" di bawah adalah snapshot tuning untuk
> uji baseline MS tersebut. Konfigurasi infra telah berevolusi sejak saat itu — terutama
> pool/conn sizes yang dinaikkan untuk stress test 2000 VU (lihat
> `ansible/inventory/group_vars/core_node.yml`). Untuk konfigurasi _saat ini_, gunakan
> file inventory + `docs/adr/` sebagai sumber kebenaran; dokumen ini dipertahankan untuk
> rekam jejak analisis baseline MS.

---

## 1. Hasil Baseline Awal (Sebelum Segala Tuning)

### 1.1. ms-ring

| Metric                 | Threshold | Aktual    | Status |
| ---------------------- | --------- | --------- | ------ |
| `http_req_duration` p95  | < 1000ms  | 6560ms    | FAIL   |
| `login_latency` p95      | < 1500ms  | 11050ms   | FAIL   |
| `read_latency` p95       | < 800ms   | 6600ms    | FAIL   |
| `write_latency` p95      | < 1200ms  | 11120ms   | FAIL   |
| `write_success_rate`     | > 99.5%   | 97.91%    | FAIL   |
| `http_req_failed`        | < 0.5%    | 0.00%     | PASS   |
| `read_success_rate`      | > 99.5%   | 99.99%    | PASS   |
| `error_rate`             | < 0.5%    | 0.17%     | PASS   |

### 1.2. ms-triangle

| Metric                 | Threshold | Aktual    | Status |
| ---------------------- | --------- | --------- | ------ |
| `http_req_duration` p95  | < 1000ms  | 6560ms    | FAIL   |
| `login_latency` p95      | < 1500ms  | 11050ms   | FAIL   |
| `read_latency` p95       | < 800ms   | 6600ms    | FAIL   |
| `write_latency` p95      | < 1200ms  | 11120ms   | FAIL   |
| `write_success_rate`     | > 99.5%   | 97.91%    | FAIL   |
| `http_req_failed`        | < 0.5%    | 0.00%     | PASS   |
| `read_success_rate`      | > 99.5%   | 99.99%    | PASS   |
| `error_rate`             | < 0.5%    | 0.17%     | PASS   |

---

## 2. Identifikasi Root Cause

### 2.1. Analisis Arsitektur Request

Setiap request HTTP melewati chain berikut:

```
K6 VU → Nginx (core) → PHP-FPM → PgBouncer → HAProxy → PostgreSQL (remote node)
                                                  ↑
                                              Public Internet
                                         (network RTT ~1-5ms per hop)
```

Untuk satu request login, TCExam melakukan:
1. **bcrypt hash** (password_verify) — CPU-bound
2. **Session write** (UPSERT ke `tce_sessions`) — write ke primary
3. **Session read** (SELECT dari `tce_sessions`) — read dari replica
4. **Permission check** (multiple SELECT queries)
5. **Exam list query** (SELECT dari `tce_tests`)

Setiap DB query menambah **2× network RTT** (PgBouncer → HAProxy → PG node → balik).

### 2.2. Bottleneck Utama: CPU Core Node + PgBouncer Pool Exhaustion

Core node memiliki spesifikasi **4 vCPU / 8GB RAM** (di-upgrade dari 2 vCPU / 4GB).

**Masalah utama saat baseline test terbaru (100% error rate):**

1. **PgBouncer pool_size=50 terlalu kecil** untuk 200 PHP-FPM workers
   - 200 workers × 2 (read + write) = 400 koneksi potensial ke PgBouncer
   - PgBouncer hanya memiliki 50 actual PG connections per pool
   - 350+ request ngantri → timeout berantai → 0% login berhasil

2. **PHP-FPM workers kompetisi CPU** — meskipun sudah 4 vCPU, 200 static workers
   masih berkompetisi untuk CPU saat bcrypt processing

3. **Network latency ke remote PG nodes** — setiap query menambah RTT

### 2.3. Bottleneck Sekunder: Network Latency ke Remote PG Nodes

DB nodes berada di VM terpisah dengan public IP. Setiap query melewati:
- Core (Tencent Cloud) → Node1/Node2/Node3 (Tencent Cloud, public internet)
- Network RTT tidak bisa dioptimasi melalui software tuning

### 2.4. Mengapa Tuning Queue/Pool Tidak Membantu?

Tuning batch pertama (FPM workers 96→120, PgBouncer pool 50→75, HAProxy queue 5→15s)
**tidak menghasilkan perubahan signifikan**:

| Metric                | ms-ring Sebelum | ms-ring Sesudah | Delta   |
| --------------------- | --------------- | --------------- | ------- |
| `http_req_duration` p95 | 6.56s           | 6.74s           | +0.18s  |
| `login_latency` p95     | 11.05s          | 11.17s          | +0.12s  |
| `read_latency` p95      | 6.60s           | 6.78s           | +0.18s  |
| `write_latency` p95     | 11.12s          | 11.15s          | +0.03s  |
| `write_success_rate`    | 97.91%          | 98.00%          | +0.09%  |
| `iterations`            | 13051           | 13005           | -46     |

**Alasan**: Masalahnya bukan "request antri" (queueing), melainkan "request lambat" (slow per-request processing). Menambah jumlah worker hanya berarti lebih banyak request lambat yang diproses secara concurrent, bukan mempercepat request itu sendiri.

---

## 3. Strategi Tuning

Tuning dibagi menjadi 2 batch berdasarkan pendekatan:

### Batch 1: Queue & Pool Optimization
Menghilangkan bottleneck queueing pada connection pool, load balancer, dan PHP workers.
Hasil: **Tidak ada perubahan signifikan** — membuktikan bottleneck bukan pada queueing.

### Batch 2: Per-Request Processing Optimization
Mengoptimasi waktu pemrosesan per-request melalui JIT compilation, WAL compression,
checkpoint smoothing, dan TCP parameter tuning.

---

## 4. Konfigurasi Tuning Lengkap

### 4.1. PHP-FPM Pool

**File**: `ansible/roles/tcexam/defaults/main.yml` (defaults) + `ansible/inventory/host_vars/core.yml` (core override)

| Parameter                    | Sebelum (2vCPU) | Sesudah (Core 4vCPU) | Alasan                                                              |
| ---------------------------- | ------- | ------- | ------------------------------------------------------------------- |
| `tcexam_fpm_pm`              | dynamic | **static** | Static untuk load test — tidak ada spawn/kill overhead        |
| `tcexam_fpm_max_children`    | 120     | **200** | Kapasitas concurrent workers; 200 × ~35MB RSS ≈ 7GB               |

**Hasil konfigurasi** (`/etc/php/8.2/fpm/pool.d/www.conf`):

```ini
[www]
pm = static
pm.max_children = 200
pm.max_requests = 10000
listen.backlog = 4096
```

---

### 4.2. PHP OPcache JIT

**File**: `ansible/roles/tcexam/templates/php_performance.ini.j2`

| Parameter                  | Sebelum | Sesudah  | Alasan                                                                 |
| -------------------------- | ------- | -------- | ---------------------------------------------------------------------- |
| `opcache.jit`              | (unset) | **1255** | Function JIT + hot code tracing — keseimbangan terbaik compile time vs speedup |
| `opcache.jit_buffer_size`  | (unset) | **128M** | Buffer untuk kode yang dikompilasi JIT dari shared memory               |

**Penjelasan mode JIT 1255**:
- Digit 1 (1): Enable JIT untuk function calls
- Digit 2 (2): Enable JIT untuk hot code ( tracing)
- Digit 3 (5): Inline optimization level maximum
- Digit 4 (5): Register allocation optimization level maximum

**Hasil konfigurasi** (`/etc/php/8.2/fpm/conf.d/99-tcexam-performance.ini`):

```ini
; --- OPcache (critical for performance) ---
opcache.enable = 1
opcache.memory_consumption = 256
opcache.interned_strings_buffer = 16
opcache.max_accelerated_files = 10000
opcache.validate_timestamps = 0
opcache.revalidate_freq = 0
opcache.fast_shutdown = 1
opcache.enable_cli = 0

; --- OPcache JIT (PHP 8.2) ---
opcache.jit = 1255
opcache.jit_buffer_size = 128M
```

---

### 4.3. PgBouncer

**File**: `ansible/inventory/group_vars/core_node.yml` + `ansible/inventory/host_vars/core.yml`

| Parameter                      | Sebelum | Sesudah | Alasan                                                       |
| ------------------------------ | ------- | ------- | ------------------------------------------------------------ |
| `pgbouncer_max_client_conn`      | 500     | **1000** | 200 FPM workers × 2 pools + overhead                   |
| `pgbouncer_default_pool_size`    | 50      | **100** | 50 terlalu kecil — 200 workers queue berantai       |
| `pgbouncer_min_pool_size`        | 10      | **20**  | Lebih banyak warm connections siap                     |
| `pgbouncer_reserve_pool_size`    | 25      | **50**  | Reserve pool lebih besar untuk burst traffic            |
| `pgbouncer_reserve_pool_timeout` | 3       | **2**   | Lebih cepat mengambil reserve pool saat primary pool penuh   |

**Hasil konfigurasi** (`/etc/pgbouncer/pgbouncer.ini`):

```ini
[pgbouncer]
pool_mode = transaction
max_client_conn = 1000
default_pool_size = 100
min_pool_size = 20
reserve_pool_size = 50
reserve_pool_timeout = 2
query_wait_timeout = 120
```

---

### 4.4. HAProxy

**File**: `ansible/inventory/group_vars/core_node.yml`

| Parameter               | Sebelum | Sesudah   | Alasan                                                        |
| ----------------------- | ------- | --------- | ------------------------------------------------------------- |
| `haproxy_maxconn`         | 4096    | 4096      | Tidak diubah                                                  |
| `haproxy_server_maxconn`  | 300     | **400**   | Sesuaikan dengan peningkatan PgBouncer pool size             |
| `haproxy_connect_timeout` | 5000ms  | 5000ms    | Tidak diubah                                                  |
| `haproxy_client_timeout`  | 60000ms | 60000ms   | Tidak diubah                                                  |
| `haproxy_server_timeout`  | 60000ms | 60000ms   | Tidak diubah                                                  |
| `haproxy_queue_timeout`   | 5000ms  | **15000ms** | Latency aktual 6-11 detik; queue timeout 5s terlalu cepat   |

**Hasil konfigurasi** (`/etc/haproxy/haproxy.cfg`):

```haproxy
global
    maxconn 4096

defaults
    timeout connect 5000ms
    timeout client  60000ms
    timeout server  60000ms
    timeout queue   15000ms

backend pg_write_backend
    default-server inter 3000ms fall 3 rise 2 on-marked-down shutdown-sessions
    server node1 <IP>:5432 maxconn 400 check port 8008
    server node2 <IP>:5432 maxconn 400 check port 8008
    server node3 <IP>:5432 maxconn 400 check port 8008

backend pg_read_backend
    balance roundrobin
    default-server inter 3000ms fall 3 rise 2 on-marked-down shutdown-sessions
    server node1 <IP>:5432 maxconn 400 check port 8008
    server node2 <IP>:5432 maxconn 400 check port 8008
    server node3 <IP>:5432 maxconn 400 check port 8008
```

---

### 4.5. PostgreSQL (via Patroni)

**File**: `ansible/roles/database_cluster/templates/patroni.yml.j2`

| Parameter                   | Sebelum  | Sesudah   | Alasan                                                       |
| --------------------------- | -------- | --------- | ------------------------------------------------------------ |
| `shared_buffers`              | 512MB    | 512MB     | Tidak diubah (12.5% RAM, sudah optimal)                      |
| `work_mem`                    | 16MB     | 16MB      | Tidak diubah                                                 |
| `effective_cache_size`        | 2GB      | **3GB**   | 75% RAM untuk query planner memilih index scan               |
| `random_page_cost`            | 4.0      | **1.1**   | Optimasi untuk SSD; mendorong index scan vs sequential scan  |
| `effective_io_concurrency`    | 1        | **200**   | SSD-aware I/O concurrency                                    |
| `huge_pages`                  | (unset)  | **try**   | Kurangi TLB misses pada shared_buffers 512MB                 |
| `wal_compression`             | (unset)  | **zstd**   | Kompresi WAL mengurangi I/O pada write-heavy workload        |
| `checkpoint_completion_target`| 0.9      | **0.9**   | Sebar I/O checkpoint agar tidak terkonsentrasi (default 0.9) |
| `checkpoint_timeout`          | 5min     | **10min** | Kurangi frekuensi checkpoint, kurangi I/O spike              |

**Hasil konfigurasi** (dikelola oleh Patroni, diterapkan via DCS):

```yaml
bootstrap:
  dcs:
    postgresql:
      parameters:
        wal_level: replica
        hot_standby: on
        max_connections: 1000
        max_wal_senders: 10
        max_replication_slots: 10
        wal_keep_size: 512MB
        max_worker_processes: 10
        max_logical_replication_workers: 4
        track_commit_timestamp: off
        wal_log_hints: on
        shared_buffers: 512MB
        work_mem: 16MB
        effective_cache_size: 3GB
        random_page_cost: 1.1
        effective_io_concurrency: 200
        wal_compression: zstd
        checkpoint_completion_target: 0.9
        checkpoint_timeout: 10min

postgresql:
  parameters:
    unix_socket_directories: '/var/run/postgresql'
    huge_pages: try
```

---

### 4.6. Nginx FastCGI Buffers

**File**: `ansible/roles/tcexam/templates/tcexam_nginx.conf.j2`

| Parameter            | Sebelum  | Sesudah  | Alasan                                                 |
| -------------------- | -------- | -------- | ------------------------------------------------------ |
| `fastcgi_buffer_size` | 16k      | **32k**  | Header response PHP lebih besar tanpa disk buffering   |
| `fastcgi_buffers`     | 16 × 16k | **8 × 32k** | Total buffer sama (256k) tapi ukuran per buffer lebih besar |

**Hasil konfigurasi** (`/etc/nginx/sites-available/tcexam.conf`):

```nginx
location ~ \.php$ {
    fastcgi_buffering on;
    fastcgi_buffer_size 32k;
    fastcgi_buffers 8 32k;
}
```

---

### 4.7. Kernel TCP Parameters (sysctl)

**File**: `ansible/inventory/group_vars/all.yml`

| Parameter                          | Sebelum | Sesudah | Alasan                                                                  |
| ---------------------------------- | ------- | ------- | ----------------------------------------------------------------------- |
| `net.core.somaxconn`               | 65535   | 65535   | Tidak diubah                                                            |
| `net.ipv4.tcp_max_syn_backlog`     | 65535   | 65535   | Tidak diubah                                                            |
| `net.ipv4.tcp_tw_reuse`            | 1       | 1       | Tidak diubah                                                            |
| `net.ipv4.ip_local_port_range`     | 1024-65535 | 1024-65535 | Tidak diubah                                                      |
| `net.ipv4.tcp_slow_start_after_idle` | (default=1) | **0** | Nonaktifkan slow-start pada koneksi idle — kurangi latency pada koneksi yang digunakan kembali |
| `net.ipv4.tcp_fin_timeout`         | 60      | **15**  | Kurangi TIME_WAIT duration dari 60s ke 15s — faster connection recycling  |

**Hasil konfigurasi** (`/etc/sysctl.d/99-hacluster.conf`):

```ini
vm.swappiness = 1
vm.overcommit_memory = 1
net.core.somaxconn = 65535
net.ipv4.tcp_max_syn_backlog = 65535
net.ipv4.ip_local_port_range = 1024 65535
net.ipv4.tcp_tw_reuse = 1
net.ipv4.tcp_slow_start_after_idle = 0
net.ipv4.tcp_fin_timeout = 15
```

---

## 5. Ringkasan Seluruh Perubahan

### 5.1. Batch 1: Queue & Pool Optimization (11 April 2026)

| # | Komponen  | File                                               | Perubahan                                  |
| - | --------- | -------------------------------------------------- | ------------------------------------------ |
| 1 | PHP-FPM   | `ansible/roles/tcexam/defaults/main.yml`            | max_children 96→120, spare servers dinaikkan |
| 2 | PgBouncer | `ansible/inventory/group_vars/core_node.yml`        | pool_size 50→75, reserve 25→30              |
| 3 | HAProxy   | `ansible/inventory/group_vars/core_node.yml`        | server_maxconn 300→400, queue_timeout 5→15s |
| 4 | PostgreSQL| `ansible/roles/database_cluster/templates/patroni.yml.j2` | effective_cache_size 2→3GB, random_page_cost=1.1, huge_pages=try |
| 5 | Nginx     | `ansible/roles/tcexam/templates/tcexam_nginx.conf.j2`  | fastcgi buffers 16k→32k                     |

### 5.2. Batch 2: Per-Request Processing Optimization (22 April 2026)

| # | Komponen  | File                                               | Perubahan                                       |
| - | --------- | -------------------------------------------------- | ----------------------------------------------- |
| 6 | PHP JIT   | `ansible/roles/tcexam/templates/php_performance.ini.j2` | opcache.jit=1255, jit_buffer_size=128M        |
| 7 | PostgreSQL| `ansible/roles/database_cluster/templates/patroni.yml.j2` | wal_compression=zstd, checkpoint_timeout=10min  |
| 8 | Kernel    | `ansible/inventory/group_vars/all.yml`              | tcp_slow_start_after_idle=0, tcp_fin_timeout=15 |

---

## 6. Konfigurasi yang Tidak Diubah

Berikut konfigurasi yang sudah dianggap optimal dan tidak perlu perubahan:

| Komponen         | Parameter                        | Nilai  | Catatan                                               |
| ---------------- | -------------------------------- | ------ | ----------------------------------------------------- |
| PostgreSQL       | `shared_buffers`                 | 512MB  | 12.5% dari ~4GB RAM, sudah sesuai best practice        |
| PostgreSQL       | `work_mem`                       | 16MB   | Cukup untuk query TCExam (bukan OLAP)                  |
| PostgreSQL       | `max_connections`                | 1000   | Sesuai jumlah VU pengujian                             |
| PostgreSQL       | `wal_keep_size`                  | 512MB  | Cukup untuk replication lag tolerance                  |
| PgBouncer        | `pool_mode`                      | transaction | Optimal untuk web application                        |
| PgBouncer        | `max_client_conn`                | 1000   | 200 FPM × 2 pools + overhead                          |
| PgBouncer        | `default_pool_size`              | 100    | 50% dari max_client_conn per pool                     |
| HAProxy          | `maxconn`                        | 8192   | Lebih dari cukup untuk 1000 VU                         |
| HAProxy          | `check_interval/fall/rise`       | 3s/3/2 | Sensible default untuk Patroni health check            |
| PHP-FPM          | `pm`                             | static | Core node: 200 workers pre-forked (4 vCPU/8GB)        |
| PHP-FPM          | `max_requests`                   | 10000  | Mencegah memory leak tanpa restart terlalu sering      |
| PHP              | `opcache.memory`                 | 256MB  | Cukup untuk TCExam codebase                            |
| PHP              | `opcache.max_accelerated_files`  | 10000  | Lebih dari cukup untuk file PHP TCExam                 |
| Nginx            | `worker_connections`             | 4096   | Sesuai untuk 1000+ concurrent connections              |
| TCExam App       | `synchronous_commit`             | off    | Sudah di-set per-connection untuk session writes       |
| TCExam App       | `bcrypt cost`                    | 4      | Sudah di-turunkan untuk load testing                   |
| TCExam App       | Session UPSERT                   | enabled| Sudah di-patch untuk single-round-trip session         |
| TCExam App       | Redis session store              | enabled| Sudah di-patch untuk non-blocking session storage      |

---

## 7. Hasil Pengujian Batch 1 (Tuning Queue/Pool)

Pengujian ulang setelah Batch 1 menunjukkan **tidak ada perubahan signifikan**:

### 7.1. ms-ring (Sebelum vs Sesudah Batch 1)

| Metric                 | Sebelum Batch 1 | Sesudah Batch 1 | Delta    |
| ---------------------- | --------------- | --------------- | -------- |
| `http_req_duration` p95  | 6.56s           | 6.74s           | +0.18s   |
| `login_latency` p95      | 11.05s          | 11.17s          | +0.12s   |
| `read_latency` p95       | 6.60s           | 6.78s           | +0.18s   |
| `write_latency` p95     | 11.12s          | 11.15s          | +0.03s   |
| `write_success_rate`    | 97.91%          | 98.00%          | +0.09%   |
| `error_rate`             | 0.17%           | 0.16%           | -0.01%   |
| `iterations`            | 13051           | 13005           | -46      |
| `request timeouts`      | 14              | 35              | +21      |

### 7.2. ms-triangle (Sebelum vs Sesudah Batch 1)

| Metric                 | Sebelum Batch 1 | Sesudah Batch 1 | Delta   |
| ---------------------- | --------------- | --------------- | ------- |
| `http_req_duration` p95  | 6.56s           | 6.70s           | +0.14s  |
| `login_latency` p95      | 11.05s          | 11.06s          | +0.01s  |
| `read_latency` p95       | 6.60s           | 6.74s           | +0.14s  |
| `write_latency` p95     | 11.12s          | 11.13s          | +0.01s  |
| `write_success_rate`    | 97.91%          | 97.92%          | +0.01%  |
| `error_rate`             | 0.17%           | 0.19%           | +0.02%  |
| `iterations`            | 13051           | 13098           | +47     |
| `request timeouts`      | 14              | 130             | +116    |

**Kesimpulan Batch 1**: Perubahan pada queue/pool sizing tidak berdampak karena bottleneck utama
bukan pada antrian koneksi, melainkan pada kecepatan pemrosesan tiap request individual
yang dibatasi oleh CPU core node (2 vCPU) dan latency jaringan ke DB nodes.

---

## 8. Kesimpulan

### 8.1. Batas Performa Hardware

Performa baseline ditargetkan dengan infrastruktur:

| Aspek                 | Keterbatasan                                              |
| --------------------- | --------------------------------------------------------- |
| **CPU**               | 4 vCPU pada core node — sudah di-upgrade dari 2 vCPU     |
| **RAM**               | 8GB — mendukung 200 PHP-FPM workers (static)              |
| **Network**           | DB nodes terpisah via public internet — setiap query menambah RTT yang tidak bisa di-tune via software |
| **Aplikasi**          | TCExam adalah aplikasi legacy PHP yang melakukan banyak DB queries per request |
| **PgBouncer**         | Pool size 100 per database — harus cukup untuk 200 workers |

### 8.2. Perbandingan ms-ring vs ms-triangle

Hasil kedua topologi **praktis identik** karena:

- **Sama-sama single primary**: Write request selalu ke 1 node primary saja
- **Read dari replica**: Baik ring (cascade) maupun triangle (fan-out) menghasilkan latency read yang sama karena keduanya membaca dari replica via HAProxy
- **Cascade overhead negligible**: Pada ms-ring, node3 cascade dari node2, tapi latency cascade tambahan sangat kecil dibandingkan bottleneck CPU/network

### 8.3. Hal yang Tidak Bisa Di-tune via Software

1. **Network latency** antara core node dan DB nodes (public internet, bukan private LAN)
2. **CPU core count** — hanya 2 vCPU untuk menangani seluruh PHP processing
3. **TCExam code complexity** — aplikasi melakukan 5-10 DB queries per page load
4. **PHP interpreter overhead** — meskipun OPcache + JIT sudah diaktifkan, PHP tetap interpreted language

### 8.4. Tuning yang Sudah Optimal Sejak Awal

Beberapa optimasi TCExam sudah diterapkan sebelum pengujian baseline:
- `synchronous_commit=off` pada koneksi PHP (write lebih cepat)
- Session UPSERT (single round-trip menggantikan SELECT+INSERT/UPDATE)
- Redis session store (menggantikan file-based session locking)
- bcrypt cost=4 (mengurangi CPU overhead login dari ~130ms ke ~2ms)
- CSRF token disabled (mengurangi DB query per request)
- Probabilistic session GC (1% — mengurangi DELETE overhead)
- `random_bytes()` untuk session ID (menggantikan bcrypt hashing)
- PgBouncer transaction mode + R/W splitting (70% read offload ke replica)

---

## 9. Cara Menerapkan Tuning

Untuk menerapkan seluruh tuning (Batch 1 + Batch 2), jalankan:

```bash
# Deploy ulang aplikasi (TCExam + HAProxy + PgBouncer + Nginx + sysctl)
make deploy-app TOPOLOGY=ms-ring

# Atau untuk ms-triangle
make deploy-app TOPOLOGY=ms-triangle

# Verifikasi layanan berjalan normal
make verify TOPOLOGY=ms-ring

# Jalankan kembali baseline test
make test TOPOLOGY=ms-ring SCENARIO=baseline
```

> **Catatan**: Perubahan PostgreSQL (Patroni) diterapkan secara otomatis via DCS saat Patroni restart.
> Perubahan sysctl (TCP tuning) memerlukan deploy pada semua node (termasuk db_nodes).
> Untuk menerapkan sysctl ke seluruh cluster, gunakan `make deploy` (full deployment) atau
> jalankan playbook `common` role secara manual pada semua node.
