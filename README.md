# PostgreSQL HA Cluster — Evaluasi Topologi Triangle dan Ring

## Daftar Isi

1. [Gambaran Umum](#1-gambaran-umum)
2. [Infrastruktur](#2-infrastruktur)
3. [Prasyarat](#3-prasyarat)
4. [Persiapan Awal (Satu Kali)](#4-persiapan-awal-satu-kali)
5. [Deployment Lengkap](#5-deployment-lengkap)
6. [Verifikasi Cluster](#6-verifikasi-cluster)
7. [Menjalankan Load Test (K6)](#7-menjalankan-load-test-k6)
8. [Mengganti Topologi](#8-mengganti-topologi)
9. [Pengujian Failover](#9-pengujian-failover)
10. [Monitoring & Dashboard](#10-monitoring--dashboard)
11. [Seeding Data TCExam](#11-seeding-data-tcexam)
12. [Membuat Laporan Analisis](#12-membuat-laporan-analisis)
13. [Perintah Makefile Lengkap](#13-perintah-makefile-lengkap)
14. [Arsitektur Topologi](#14-arsitektur-topologi)
15. [Struktur Direktori](#15-struktur-direktori)
16. [Port & Endpoint Referensi](#16-port--endpoint-referensi)
17. [Troubleshooting](#17-troubleshooting)

---

## 1. Gambaran Umum

Project ini membandingkan performa failover (RTO/RPO) dan konsistensi data pada 4 topologi cluster PostgreSQL di bawah beban kerja identik menggunakan aplikasi **TCExam** (59 soal jaringan komputer).

| Topologi | Tipe Replikasi | Pola |
|---|---|---|
| **ms-ring** | Streaming (WAL) | node1(P) -> node2(R) -> node3(R) — cascade |
| **ms-triangle** | Streaming (WAL) | node1(P) -> node2(R) DAN node1(P) -> node3(R) — langsung |
| **mm-ring** | pglogical (active-active) | node1 -> node2 -> node3 -> node1 — sirkular |
| **mm-triangle** | pglogical (active-active) | node1 <-> node2 <-> node3 — full bidirectional |

---

## Quick Command Reference

**Seringkali digunakan:**

```bash
# 1. Smoke test (quick sanity check) — jalankan PERTAMA
make test TOPOLOGY=ms-ring SCENARIO=smoke

# 2. Lihat status cluster
make status

# 3. Run baseline test (performa normal)
make test TOPOLOGY=ms-ring SCENARIO=baseline

# 4. Ganti topologi
make switch TOPOLOGY=ms-triangle

# 5. Reset topologi (rebuild dari scratch)
make reset TOPOLOGY=ms-ring

# 6. Lihat semua command
make help
```

---

## 2. Infrastruktur

| Node | FQDN | Spec | Services |
|---|---|---|---|
| **node1** | `node1.byannurcahyo.my.id` | 2 vCPU, 4GB RAM, 60GB | PostgreSQL + Patroni + etcd + Node Exporter + Postgres Exporter |
| **node2** | `node2.byannurcahyo.my.id` | 2 vCPU, 4GB RAM, 60GB | PostgreSQL + Patroni + etcd + Node Exporter + Postgres Exporter |
| **node3** | `node3.byannurcahyo.my.id` | 2 vCPU, 4GB RAM, 60GB | PostgreSQL + Patroni + etcd + Node Exporter + Postgres Exporter |
| **core** | `core.byannurcahyo.my.id` | 4 vCPU, 8GB RAM, 60GB (di-upgrade dari 2 vCPU/4GB) | HAProxy + PgBouncer + TCExam (Nginx+PHP) + Exporters |
| **monitoring** | `monitoring.byannurcahyo.my.id` | 1 vCPU, 2GB RAM, 40GB | Prometheus + Grafana + Pushgateway + Nginx reverse proxy |
| **local** | `localhost` | PC lokal | K6 load tester + Ansible control node |

---

## 3. Prasyarat

### 3.1 Di Mesin Lokal (Control Node)

```bash
# Ansible (versi 2.14+)
sudo apt install ansible ansible-lint

# Python 3.10+
sudo apt install python3 python3-pip python3-venv

# K6 (untuk load testing)
sudo gpg -k
sudo gpg --no-default-keyring --keyring /usr/share/keyrings/k6-archive-keyring.gpg \
  --keyserver hkp://keyserver.ubuntu.com:80 --recv-keys C5AD17C747E3415A3642D57D77C6C491D6AC1D69
echo "deb [signed-by=/usr/share/keyrings/k6-archive-keyring.gpg] https://dl.k6.io/deb stable main" \
  | sudo tee /etc/apt/sources.list.d/k6.list
sudo apt update && sudo apt install k6

# pwgen (untuk generate password)
sudo apt install pwgen

# jq (untuk parsing JSON)
sudo apt install jq
```

### 3.2 Akses SSH

Pastikan mesin lokal dapat SSH ke semua 4 server **tanpa password** (menggunakan SSH key):

```bash
# Generate SSH key (jika belum ada)
ssh-keygen -t ed25519 -C "ansible@ha-cluster"

# Copy ke semua server
ssh-copy-id root@node1.byannurcahyo.my.id
ssh-copy-id root@node2.byannurcahyo.my.id
ssh-copy-id root@node3.byannurcahyo.my.id
ssh-copy-id root@core.byannurcahyo.my.id

# Verifikasi — harus bisa login tanpa diminta password
ssh root@node1.byannurcahyo.my.id "hostname"
ssh root@node2.byannurcahyo.my.id "hostname"
ssh root@node3.byannurcahyo.my.id "hostname"
ssh root@core.byannurcahyo.my.id "hostname"
```

### 3.3 DNS / /etc/hosts

Pastikan semua FQDN dapat di-resolve. Jika tidak menggunakan DNS, tambahkan di
`/etc/hosts` pada mesin lokal:

```
<IP_NODE1>  node1.byannurcahyo.my.id  node1
<IP_NODE2>  node2.byannurcahyo.my.id  node2
<IP_NODE3>  node3.byannurcahyo.my.id  node3
<IP_CORE>   core.byannurcahyo.my.id   core
```

---

## 4. Persiapan Awal (Satu Kali)

### 4.1 Clone Repository

```bash
git clone https://github.com/byannurcahyo/HA-Cluster
cd HA-Cluster
```

### 4.2 Buat Vault Password

File `.vault-password` berisi password untuk mengenkripsi/mendekripsi semua secret
Ansible. File ini **TIDAK** boleh di-commit ke git (sudah ada di `.gitignore`).

```bash
# Buat password acak
pwgen 32 1 > .vault-password
chmod 600 .vault-password

# CATAT password ini di tempat aman (password manager)
cat .vault-password
```

### 4.3 Enkripsi Semua Secret

Setiap password yang digunakan cluster harus dienkripsi dengan Ansible Vault.
Jalankan perintah berikut untuk meng-generate dan mengenkripsi setiap secret:

```bash
# 1. Password superuser PostgreSQL
ansible-vault encrypt_string \
  --vault-password-file .vault-password \
  "$(pwgen 16 1)" \
  --name 'postgresql_superuser_password'

# 2. Password user replikasi Patroni
ansible-vault encrypt_string \
  --vault-password-file .vault-password \
  "$(pwgen 16 1)" \
  --name 'patroni_replication_password'

# 3. Password user rewind Patroni
ansible-vault encrypt_string \
  --vault-password-file .vault-password \
  "$(pwgen 16 1)" \
  --name 'patroni_rewind_password'

# 4. Password admin Grafana
ansible-vault encrypt_string \
  --vault-password-file .vault-password \
  "$(pwgen 16 1)" \
  --name 'grafana_admin_password'

# 5. Password database TCExam
ansible-vault encrypt_string \
  --vault-password-file .vault-password \
  "$(pwgen 16 1)" \
  --name 'tcexam_db_password'
```

**Salin output** masing-masing perintah di atas ke file `ansible/vault/secrets.yml`,
menggantikan placeholder `REPLACE_WITH_ACTUAL_VAULT_ENCRYPTED_PASSWORD`.

Contoh output yang valid:

```yaml
postgresql_superuser_password: !vault |
  $ANSIBLE_VAULT;1.2;AES256
  61636365373066323964613839626561663562376339393834366563313338363836383462393538
  3334353437373134616564373534653764366332323064360a636564636636356163363031383237
  ...
```

### 4.4 Enkripsi Password SSH/Sudo per Node

Jika server memerlukan password sudo (bukan passwordless sudo), enkripsi juga:

```bash
# Untuk setiap node (ganti PASSWORD_NODE dengan password sudo sebenarnya)
ansible-vault encrypt_string \
  --vault-password-file .vault-password \
  'PASSWORD_NODE1' \
  --name 'ansible_become_password'
```

Salin output ke masing-masing file `ansible/inventory/host_vars/node1.yml`,
`node2.yml`, `node3.yml`, dan `core.yml`.

> **Catatan**: Jika menggunakan `root` langsung (tanpa sudo), langkah ini bisa
> dilewati — pastikan `ansible_user: root` di setiap `host_vars/`.

### 4.5 Verifikasi Koneksi

```bash
make ping
```

Output yang diharapkan:

```
node1 | SUCCESS => { "ping": "pong" }
node2 | SUCCESS => { "ping": "pong" }
node3 | SUCCESS => { "ping": "pong" }
core  | SUCCESS => { "ping": "pong" }
```

Jika ada yang gagal, periksa kembali konfigurasi SSH dan `ansible/inventory/hosts.yml`.

---

## 5. Deployment Lengkap

### 5.1 Deploy Semua Komponen (Satu Perintah)

```bash
make deploy TOPOLOGY=ms-ring
```

Perintah ini menjalankan `ansible/playbooks/deploy.yml` yang secara berurutan melakukan:

1. **Validate Topology** — Memastikan topology parameter valid (ms-ring, ms-triangle, mm-ring, mm-triangle)

2. **Common Setup** — Setup dasar sistem pada **semua node**:
   - Firewall configuration (UFW)
   - Kernel parameter tuning
   - Timezone, NTP, /etc/hosts (role: `common`)

3. **Database Cluster** — Install di **node1/2/3** (role: `database_cluster`):
   - etcd cluster untuk distributed configuration
   - PostgreSQL 17 via PGDG repository
   - Patroni untuk high availability management
   - Node Exporter dan Postgres Exporter untuk metrics

4. **Replication Setup** — Konfigurasi di **node1/2/3** sesuai topology:
   - Streaming replication (MS topologies) — WAL-based physical replication (role: `streaming_replication`)
   - pglogical active-active (MM topologies) — extension pglogical (PGDG apt); mm-triangle = full-mesh, mm-ring = cascading relay ring (role: `pglogical_replication`)
   - Replication slots management

5. **TCExam Application** — Install di **node `core`** (role: `tcexam`):
   - Nginx web server + PHP-FPM
   - TCExam application deployment
   - Application database initialization

6. **Load Balancer & Exporters** — Install di **node `core`** (role: `loadbalancer`):
   - HAProxy load balancer (R/W pool → primary, R/O pool → all nodes)
   - Node Exporter (`:9100`) + HAProxy Exporter (`:9101`) untuk metrics — di-scrape langsung oleh Prometheus (UFW core membuka port tersebut); Pushgateway tersedia sebagai jalur push tambahan

7. **Monitoring Stack** — Install di **monitoring VM** (role: `monitoring_stack`):
   - Prometheus untuk metrics collection
   - Grafana untuk dashboarding dan visualization
   - Pushgateway untuk menerima metrics yang di-push dari core
   - Nginx reverse proxy untuk serve Grafana dan Prometheus di port 80

8. **Data Seeding** — Seed data TCExam pada **node `core`**:
   - 2,205 users (2,200 siswa + 5 admin) dengan nama Indonesia
   - 59 soal unik jaringan komputer SMK (diperluas ke 500 dengan repetisi random)
   - 5 modul pembelajaran
   - 20 subjek dengan topik TKJ/RPL

9. **Verification** — Health check pada **semua komponen**:
   - etcd cluster status
   - Patroni primary/replica status
   - Replication lag
   - HAProxy backend availability
   - Monitoring stack responsiveness
   - Deployment summary report

**Estimasi waktu**: 15-30 menit (tergantung kecepatan internet dan server).

### 5.2 Deploy per Komponen (Opsional)

Jika ingin deploy secara bertahap atau hanya komponen tertentu:

```bash
# Step 1: Database cluster saja (etcd + PostgreSQL + Patroni + replication)
make deploy-db TOPOLOGY=ms-ring

# Step 2: Monitoring stack saja (Prometheus + Grafana + Pushgateway + Nginx)
make deploy-monitoring

# Step 3: Aplikasi TCExam + HAProxy + Exporters
make deploy-app TOPOLOGY=ms-ring

# Step 4: Seed data test (2,205 users Indonesia, 59 soal jaringan komputer)
make seed TOPOLOGY=ms-ring

# Step 5: Verifikasi kesehatan cluster
make verify TOPOLOGY=ms-ring
```

**Catatan**: Command di atas menggunakan Ansible tags untuk deploy sebagian komponen dari `deploy.yml`. Tags yang tersedia: `common`, `database`, `replication`, `monitoring`, `tcexam`, `loadbalancer`, `seeder`, `verify`.

### 5.3 Deploy Topologi Lain

Ganti nilai `TOPOLOGY` sesuai topologi yang diinginkan:

```bash
make deploy TOPOLOGY=ms-triangle
make deploy TOPOLOGY=mm-ring
make deploy TOPOLOGY=mm-triangle
```

---

## 6. Verifikasi Cluster

### 6.1 Verifikasi Otomatis via Ansible

```bash
make verify TOPOLOGY=ms-ring
```

Playbook ini memeriksa:
- Status etcd cluster pada setiap node
- Status Patroni REST API (role, state, scope)
- Node mana yang menjadi PRIMARY vs REPLICA
- Versi PostgreSQL yang berjalan
- Status replikasi (streaming untuk MS, pglogical active-active untuk MM)
- Replication lag pada setiap replica

### 6.2 Quick Status via Script

```bash
make status
```

### 6.3 Verifikasi Manual

```bash
# Cek Patroni status pada setiap node
curl -s http://node1.byannurcahyo.my.id:8008/patroni | jq '.role, .state'
curl -s http://node2.byannurcahyo.my.id:8008/patroni | jq '.role, .state'
curl -s http://node3.byannurcahyo.my.id:8008/patroni | jq '.role, .state'

# Cek siapa primary
curl -s http://node1.byannurcahyo.my.id:8008/primary   # 200 = primary
curl -s http://node2.byannurcahyo.my.id:8008/primary   # 200 = primary
curl -s http://node3.byannurcahyo.my.id:8008/primary   # 200 = primary

# Cek cluster topology dari Patroni
curl -s http://node1.byannurcahyo.my.id:8008/cluster | jq

# Cek etcd cluster health
ssh root@node1.byannurcahyo.my.id \
  "ETCDCTL_API=3 etcdctl endpoint health --cluster"

# Cek HAProxy stats (buka di browser)
# http://core.byannurcahyo.my.id:7000

# Cek koneksi PostgreSQL via HAProxy
psql -h core.byannurcahyo.my.id -p 5000 -U postgres -c "SELECT version();"
```

---

## 7. Menjalankan Load Test (K6)

> **Penting**: K6 dijalankan dari **mesin lokal**, bukan dari server.
> Pastikan K6 sudah terinstall (`k6 version`).

### 7.0 Tabel Perbandingan Semua Scenarios

| Scenario | VUs | Durasi | Tujuan | Kapan Gunakan |
|----------|-----|--------|--------|---------------|
| **Smoke** | 0→50→0 | ~3 min (fixed) | Sanity check quick end-to-end | Sebelum baseline/stress test |
| **Baseline** | 0→1000→0 | ~60 min default (configurable via `DURATION`) | Performa normal & baseline metrics | Production load testing |
| **Stress** | 0→500→1000→1500→2000→2500→0 (7 stage) | ~60 min default (configurable) | Breaking point & degradation | Kapasitas planning |
| **Failover** | 0→1000→0 | ~60 min default (configurable) | RTO/RPO saat primary failure | Disaster recovery validation |

> **Catatan**: `VUS`, `DURATION` (menit, 5–120), dan `INJECT_AT` dapat di-override via `make test ... VUS=... DURATION=... INJECT_AT=...`. Smoke memiliki durasi tetap (tidak menerima `DURATION`). Ramp-up/ramp-down dihitung otomatis dari total durasi.

**Penjelasan detail:**

#### Smoke Test (Recommended untuk start)
- **Purpose**: Quick sanity check sebelum test yang lebih berat
- **Duration**: 3 menit (30s ramp up + 2m sustained + 30s ramp down)
- **Load**: 100 VU
- **Workload**: 100% read-heavy (fetch questions)
- **Thresholds**: 
  - Error rate < 5%
  - Response time p95 < 3s
- **Use case**: Verifikasi cluster, aplikasi, network setup bekerja sebelum menjalankan baseline/stress

#### Baseline Test
- **Purpose**: Mendapatkan metrics performa normal (throughput, latency, error rate) untuk comparison
- **Duration**: 45 menit total
- **Load**: Ramp up 10 min (0→1000 VU) + Sustained 30 min (1000 VU) + Ramp down 5 min (1000→0 VU)
- **Workload**: 70% read (fetch soal), 30% write (submit jawaban)
- **Thresholds**:
  - Error rate < 0.5%
  - Response time p95 < 1000ms

#### Stress Test (Advanced)
- **Purpose**: Menemukan breaking point dengan load progresif
- **Duration**: ~65 menit
- **Load progression**: 
  - 500 VU (15m) → 1000 VU (15m) → 1500 VU (15m) → 2000 VU (15m) + ramp down
- **Workload**: Mixed (60% read, 40% write)
- **Special**: Auto-abort jika error rate > 5% atau latency p95 > 5000ms untuk 30+ detik
- **Use case**: Capacity planning, identify resource limits

#### Failover Test (RTO/RPO)
- **Purpose**: Mengukur Recovery Time Objective (RTO) saat primary node failure
- **Duration**: ~45 menit
- **Load**: 1000 VU continuous
- **Inject failure**: Manual pada t=20 menit (primary node stop/network partition)
- **Metrics tracked**:
  - First error timestamp
  - First recovery timestamp  
  - RTO = recovery_time - failure_time (target < 30s)
- **Use case**: Disaster recovery SLA validation

---

### 7.1 Menjalankan Smoke Test (Recommended Start Here)

**Jalankan quick sanity check sebelum test yang lebih berat:**

```bash
make test TOPOLOGY=ms-ring SCENARIO=smoke
```

Atau jalankan langsung:

```bash
cd k6
./run.sh --topology ms-ring --scenario smoke
```

**Output**: Akan berjalan selama ~3 menit dan output ke `docs/results/smoke/ms-ring_<timestamp>.json`

---

### 7.2 Scenario 1 — Baseline (Beban Normal)

Menguji performa cluster di bawah beban 1000 virtual users selama 45 menit.

```bash
make test TOPOLOGY=ms-ring SCENARIO=baseline
```

Atau jalankan langsung:

```bash
cd k6
./run.sh --topology ms-ring --scenario baseline
```

**Konfigurasi**:
- Ramp up: 0 -> 1000 VUs dalam 10 menit
- Sustained: 1000 VUs selama 30 menit
- Ramp down: 1000 -> 0 VUs dalam 5 menit
- Workload: 70% read (fetch soal), 30% write (submit jawaban)

**Threshold**:
- Response time p95 < 1000ms
- Error rate < 0.5%

### 7.3 Scenario 2 — Failover Under Load

Menguji failover dengan beban 1000 VUs. Failure di-inject secara manual pada t=20 menit.

**Terminal 1** — Jalankan K6:
```bash
make test TOPOLOGY=ms-ring SCENARIO=failover
```

**Terminal 2** — Inject failure pada menit ke-20 (sesuai timer):
```bash
# Tunggu sampai K6 berjalan ~20 menit, lalu:
make failover-inject
```

**Terminal 3** — Monitor recovery:
```bash
make failover-monitor
```

K6 akan mengukur:
- Timestamp error pertama setelah failure
- Timestamp request sukses pertama setelah recovery
- RTO = recovery_time - failure_time

### 7.4 Scenario 3 — Stress Test (Beban Progresif)

Meningkatkan beban secara bertahap untuk menemukan breaking point.

```bash
make test TOPOLOGY=ms-ring SCENARIO=stress
```

**Konfigurasi**:
- 500 VUs (15 menit) -> 1000 VUs (15 menit) -> 1500 VUs (15 menit) -> 2000 VUs (15 menit)
- Auto-stop jika error rate > 5% ATAU latency p95 > 5000ms

### 7.5 Output Hasil Test

Hasil test disimpan otomatis di:

```
docs/results/<scenario>/<topology>_<timestamp>.json
```

Contoh: `docs/results/smoke/ms-ring_20260329_112030.json`

---

## 8. Mengganti Topologi

Untuk mengganti topologi **tanpa rebuild VM dari awal**:

### 8.1 Switch Topologi

```bash
# Dari ms-ring ke ms-triangle
make switch TOPOLOGY=ms-triangle

# Dari ms-triangle ke mm-ring
make switch TOPOLOGY=mm-ring

# Dari mm-ring ke mm-triangle
make switch TOPOLOGY=mm-triangle
```

**Proses yang dilakukan `switch_topology.yml`**:

1. Menghentikan Patroni pada semua DB node
2. Membersihkan konfigurasi replikasi lama (drop subscription/publication jika MM)
3. Membersihkan data etcd (scope lama)
4. Menghapus data directory PostgreSQL
5. Mengubah template Patroni config sesuai topologi baru
6. Memulai ulang Patroni secara berurutan (node1 pertama sebagai primary)
7. Mengkonfigurasi replikasi sesuai topologi baru
8. Memverifikasi cluster

### 8.2 Full Reset + Re-deploy + Re-seed

Jika ingin reset total dan mulai dari awal:

```bash
make reset TOPOLOGY=ms-ring
```

Ini menjalankan `switch_topology` lalu `seed_data` secara berurutan.

### 8.3 Prosedur Testing Lengkap (4 Topologi)

Untuk menjalankan test lengkap pada semua topologi:

```bash
# === TOPOLOGI 1: ms-ring ===
make deploy TOPOLOGY=ms-ring
make test TOPOLOGY=ms-ring SCENARIO=baseline
make test TOPOLOGY=ms-ring SCENARIO=failover    # + inject failure
make test TOPOLOGY=ms-ring SCENARIO=stress

# === TOPOLOGI 2: ms-triangle ===
make switch TOPOLOGY=ms-triangle
make seed TOPOLOGY=ms-triangle
make test TOPOLOGY=ms-triangle SCENARIO=baseline
make test TOPOLOGY=ms-triangle SCENARIO=failover
make test TOPOLOGY=ms-triangle SCENARIO=stress

# === TOPOLOGI 3: mm-ring ===
make switch TOPOLOGY=mm-ring
make seed TOPOLOGY=mm-ring
make test TOPOLOGY=mm-ring SCENARIO=baseline
make test TOPOLOGY=mm-ring SCENARIO=failover
make test TOPOLOGY=mm-ring SCENARIO=stress

# === TOPOLOGI 4: mm-triangle ===
make switch TOPOLOGY=mm-triangle
make seed TOPOLOGY=mm-triangle
make test TOPOLOGY=mm-triangle SCENARIO=baseline
make test TOPOLOGY=mm-triangle SCENARIO=failover
make test TOPOLOGY=mm-triangle SCENARIO=stress

# === GENERATE LAPORAN ===
make report TOPOLOGY=ms-ring
make report TOPOLOGY=ms-triangle
make report TOPOLOGY=mm-ring
make report TOPOLOGY=mm-triangle
```

---

## 9. Pengujian Failover

### 9.1 Prosedur Failover Step-by-Step

**Langkah 1** — Identifikasi primary saat ini:

```bash
curl -s http://node1.byannurcahyo.my.id:8008/patroni | jq '.role'
curl -s http://node2.byannurcahyo.my.id:8008/patroni | jq '.role'
curl -s http://node3.byannurcahyo.my.id:8008/patroni | jq '.role'
```

**Langkah 2** — Jalankan K6 failover scenario (Terminal 1):

```bash
cd k6
./run.sh --topology ms-ring --scenario failover
```

**Langkah 3** — Tunggu ~20 menit, lalu inject failure (Terminal 2):

```bash
# Catat timestamp injection
INJECT_TIME=$(date +%s)
echo "Failure injected at: $INJECT_TIME"

# Matikan Patroni pada node primary
ssh root@node1.byannurcahyo.my.id "systemctl stop patroni"
```

**Langkah 4** — Monitor recovery (Terminal 3):

```bash
# Script ini otomatis polling sampai ada primary baru
cd scripts/failover
bash record_rto.sh $INJECT_TIME
```

Output:
```
RECOVERY_DETECTED: 1710501245 NODE: node2 RTO: 12s
```

**Langkah 5** — Setelah test selesai, verifikasi konsistensi data:

```bash
make consistency-check
```

**Langkah 6** — Kembalikan node yang dimatikan:

```bash
ssh root@node1.byannurcahyo.my.id "systemctl start patroni"
```

### 9.2 Inject Failure Otomatis

```bash
# Inject failure pada node1 (default primary)
make failover-inject

# Monitor RTO
make failover-monitor

# Verifikasi konsistensi data setelah failover
make consistency-check
```

---

## 9.5 Catatan Arsitektur Monitoring

**Mengapa monitoring di VM terpisah?**

Monitoring stack dijalankan pada VM terpisah (`monitoring.byannurcahyo.my.id`) bukan di core node karena:

1. **Resource Isolation**: Prometheus dan Grafana membutuhkan resource CPU/RAM untuk scrape metrics dan render dashboard. Memisahkan dari core node memastikan load testing tidak terdampak oleh aktivitas monitoring.

2. **Metrics Accuracy**: Kalau monitoring di core, metrics dari core node akan mencakup overhead Prometheus/Grafana, membuat analisis performa jadi tidak akurat.

3. **Scalability**: Monitoring dapat di-scale independently dari cluster aplikasi.

**Mengapa menggunakan Pushgateway?**

Core node berada di belakang firewall provider yang hanya membuka port 80/443. Solusi untuk metrics collection dari core:

- **Option A (Digunakan)**: Push model dengan Pushgateway
  - Core node (HAProxy, TCExam, exporters) **push** metrics ke Pushgateway di monitoring VM via HTTPS
  - Prometheus scrape metrics dari Pushgateway (lokal di monitoring VM)
  - Keuntungan: Tidak perlu buka port 9100/9101/9187 di core
  - Keuntungan: Reliable ketika network temporary down (Pushgateway buffer metrics)

- **Option B (Tidak digunakan)**: Pull model dengan tunnel
  - Memerlukan SSH tunnel atau VPN untuk expose metrics port
  - Lebih kompleks dan riskier dari security perspective

**Arsitektur Metrics Flow:**

```
node1 ──[scrape:9100]──┐
node2 ──[scrape:9100]──┼─→ Prometheus (monitoring VM)
node3 ──[scrape:9100]──┤
                       │
                core ──[push:9091]→ Pushgateway (monitoring VM) ──[scrape]→ Prometheus
                       
Prometheus ──[visualize]→ Grafana (monitoring VM)
```

---

## 10. Monitoring & Dashboard

Monitoring stack berjalan di server terpisah (`monitoring.byannurcahyo.my.id`) untuk memaksimalkan resource pada core server dan isolasi dari beban testing.

### 10.1 URL Akses Dashboard

| Service | URL | Credentials |
|---|---|---|
| **Grafana** | `http://monitoring.byannurcahyo.my.id/` | `admin` / (password dari vault) |
| **Prometheus** | `http://monitoring.byannurcahyo.my.id/prometheus/` | — |
| **HAProxy Stats** | `http://core.byannurcahyo.my.id:7000/` | — |
| **TCExam (Public)** | `http://core.byannurcahyo.my.id/` | akun seed sesuai kebutuhan |
| **TCExam (Admin)** | `http://core.byannurcahyo.my.id/admin/code/index.php` | `admin1` / `password123` |
| **Patroni REST** | `http://nodeN.byannurcahyo.my.id:8008/patroni` | — |

**Catatan**: Monitoring stack (Prometheus + Grafana + Pushgateway) berjalan di VM `monitoring` terpisah, bukan di `core`. Hal ini memastikan testing metrics tidak terdampak oleh load testing yang sedang berjalan di core.

### 10.2 Grafana Dashboard

4 dashboard tersedia otomatis di folder "PostgreSQL Cluster":

| Dashboard | Fungsi |
|---|---|
| **Cluster Overview** | Status node, replication lag, HAProxy backend, koneksi aktif |
| **Failover Analysis** | Timeline leader election, RTO, error spike |
| **Performance Metrics** | Throughput TPS, latency p50/p95/p99, error rate |
| **Stress Test Results** | CPU/Memory/Disk/Network per node, breaking point |

### 10.3 Prometheus Queries Berguna

```promql
# Replication lag dalam detik
pg_replication_lag_seconds

# Status Patroni (1 = primary)
patroni_primary

# Rate transaksi per detik
rate(pg_stat_database_xact_commit{datname="tcexam"}[5m])

# CPU usage per node
100 - (avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)

# HAProxy active sessions
haproxy_frontend_current_sessions

# Core metrics via Pushgateway
push_time_seconds{job="node_exporter",instance="core.byannurcahyo.my.id"}
push_time_seconds{job="haproxy_exporter",instance="core.byannurcahyo.my.id"}
```

### 10.4 Troubleshooting Monitoring

**Jika metrics core tidak muncul di Grafana**:

```bash
# 1. Cek Pushgateway di monitoring VM
ssh root@monitoring.byannurcahyo.my.id
systemctl status pushgateway
curl -s http://127.0.0.1:9091/metrics | grep 'core.byannurcahyo.my.id'

# 2. Cek push script di core (yang push metrics ke Pushgateway)
ssh root@core.byannurcahyo.my.id
crontab -l | grep push_metrics
tail -20 /var/log/push_metrics.log
/usr/local/bin/push_metrics.sh  # Test manual push

# 3. Cek Prometheus targets di monitoring VM
curl -s 'http://monitoring.byannurcahyo.my.id/prometheus/api/v1/targets' | jq '.data.activeTargets[] | {instance: .labels.instance, health: .health}'

# 4. Cek Prometheus scrape config
ssh root@monitoring.byannurcahyo.my.id
cat /etc/prometheus/prometheus.yml | grep -A 20 "job_name"
```

**Jika Grafana/Prometheus tidak accessible**:

```bash
# 1. Cek Nginx di monitoring VM
ssh root@monitoring.byannurcahyo.my.id
systemctl status nginx
curl -s http://localhost/ | head -20

# 2. Cek Grafana logs
journalctl -u grafana-server -n 50 --no-pager

# 3. Cek Prometheus logs
journalctl -u prometheus -n 50 --no-pager

# 4. Test DNS resolution
nslookup monitoring.byannurcahyo.my.id
ping -c 3 monitoring.byannurcahyo.my.id
```

**Jika exporters tidak muncul di Prometheus**:

```bash
# 1. Cek apakah exporter sedang berjalan di DB node
ssh root@node1.byannurcahyo.my.id
systemctl status node-exporter
systemctl status postgres-exporter
curl -s http://127.0.0.1:9100/metrics | head -20

# 2. Cek apakah HAProxy exporter berjalan di core
ssh root@core.byannurcahyo.my.id
systemctl status haproxy-exporter
curl -s http://127.0.0.1:9101/metrics | head -20

# 3. Verifikasi network connectivity dari monitoring ke DB nodes
ssh root@monitoring.byannurcahyo.my.id
curl -s http://node1.byannurcahyo.my.id:9100/metrics | head -5
curl -s http://node2.byannurcahyo.my.id:9100/metrics | head -5
curl -s http://node3.byannurcahyo.my.id:9100/metrics | head -5
```

---

## 11. Seeding Data TCExam

### 11.1 Seed via Ansible (Rekomendasi)

```bash
make seed TOPOLOGY=ms-ring
```

### 11.2 Seed Manual via Python

```bash
cd scripts/seeder

# Install dependencies
pip install -r requirements.txt

# Jalankan seeder (koneksi via HAProxy port 5000)
python3 seed.py \
  --host core.byannurcahyo.my.id \
  --port 5000 \
  --dbname tcexam \
  --user postgres \
  --password <PASSWORD_SUPERUSER> \
  --topology ms-ring
```

### 11.3 Data yang Di-generate

| Tabel | Jumlah | Keterangan |
|---|---|---|
| `tce_users` | 2.205 | 2200 siswa (level 1) + 5 admin (level 10) dengan **nama Indonesia** |
| `tce_modules` | 5 | Modul mata kuliah dalam Bahasa Indonesia |
| `tce_subjects` | 20 | Subjek per modul (topik TKJ/RPL dalam Bahasa Indonesia) |
| `tce_questions` | 500 | **59 soal unik** jaringan komputer SMK diulang random untuk total 500 |
| `tce_answers` | 2.000 | Jawaban (4 per soal, 1 benar) dalam Bahasa Indonesia |
| `tce_tests` | 10 | Definisi ujian (50 soal per ujian) |

**Catatan Data Indonesia:**

Seeder menggunakan **Faker locale `id_ID`** untuk generate nama Indonesia realistis (bukan hardcoded). Topik soal dan jawaban juga dalam Bahasa Indonesia, fokus pada **Jaringan Komputer tingkat SMK/Vocational** (relevant untuk thesis tentang cluster PostgreSQL di konteks distributed systems).

**Topik Soal yang Di-cover:**

- Topologi Jaringan (Bus, Star, Ring, Mesh)
- Model OSI Layer & TCP/IP
- IP Address, Subnetting, IPv4/IPv6
- Perangkat Jaringan (Router, Switch, Access Point)
- Kabel & Media Transmisi (UTP, Fiber Optic)
- Protokol (HTTP, FTP, SMTP, DNS, DHCP)
- Keamanan Jaringan (Firewall, WPA2, VPN)
- Troubleshooting (ping, ipconfig, tracert)
- Wireless Network (802.11, Channel 2.4/5 GHz)
- Cloud Computing & Virtualization (IaaS, VLAN)

---

## 12. Membuat Laporan Analisis

### 12.1 Install Dependencies

```bash
cd scripts/reporting
pip install -r requirements.txt
```

### 12.2 Generate Laporan

```bash
# Laporan untuk satu topologi
make report TOPOLOGY=ms-ring

# Atau jalankan langsung
cd scripts/reporting
python3 main.py --topology ms-ring --scenario baseline
```

### 12.3 Output Laporan

Laporan disimpan di `docs/results/`:

```
docs/results/
├── baseline/
│   ├── ms-ring_<timestamp>.json       # Raw K6 output
│   ├── ms-ring_latency.png            # Latency chart
│   ├── ms-ring_throughput.png         # Throughput chart
│   └── ms-ring_summary.csv           # Summary CSV
├── failover/
│   ├── ms-ring_failover.log          # Failover timestamps
│   ├── rto_results.log               # RTO measurements
│   └── ms-ring_consistency.json      # Consistency check results
└── stress/
    └── ms-ring_<timestamp>.json       # Stress test output
```

---

## 13. Perintah Makefile Lengkap

```bash
make help
```

| Perintah | Deskripsi |
|---|---|
| `make deploy TOPOLOGY=<topo>` | Deploy semua komponen dari awal |
| `make deploy-db TOPOLOGY=<topo>` | Deploy database cluster saja |
| `make deploy-monitoring` | Deploy monitoring stack saja |
| `make deploy-app TOPOLOGY=<topo>` | Deploy TCExam + HAProxy saja |
| `make switch TOPOLOGY=<topo>` | Switch ke topologi lain |
| `make seed TOPOLOGY=<topo>` | Seed data test TCExam |
| `make verify TOPOLOGY=<topo>` | Verifikasi kesehatan cluster |
| `make reset TOPOLOGY=<topo>` | Full reset + re-deploy |
| `make test TOPOLOGY=<topo> SCENARIO=<sce>` | Jalankan load test K6 |
| `make report TOPOLOGY=<topo>` | Generate laporan analisis |
| `make failover-inject` | Inject failure pada primary |
| `make failover-monitor` | Monitor recovery + hitung RTO |
| `make consistency-check` | Cek konsistensi data antar node |
| `make status` | Quick status cluster |
| `make ping` | Test koneksi SSH ke semua node |
| `make lint` | Lint playbook Ansible |

Nilai valid untuk `TOPOLOGY`: `ms-ring`, `ms-triangle`, `mm-ring`, `mm-triangle`

Nilai valid untuk `SCENARIO`: `baseline`, `failover`, `stress`

---

## 14. Arsitektur Topologi

### Master-Slave Ring (`ms-ring`)

```
                    Streaming Replication (Cascade)
    ┌──────────┐        ┌──────────┐        ┌──────────┐
    │  node1   │──WAL──>│  node2   │──WAL──>│  node3   │
    │ PRIMARY  │        │ REPLICA  │        │ REPLICA  │
    └──────────┘        └──────────┘        └──────────┘
         │
    ┌────┴────┐
    │ HAProxy │ :5000 (R/W) → node1
    │  core   │ :5001 (R/O) → node2, node3
    └─────────┘
```

- node3 mereplikasi dari node2 (cascade), bukan langsung dari primary
- Patroni tag: `replicatefrom: node2` pada node3
- Failover: Patroni auto-promote node2; node3 mengikuti primary baru

### Master-Slave Triangle (`ms-triangle`)

```
                    Streaming Replication (Direct)
                       ┌──────────┐
                  ┌───>│  node2   │
    ┌──────────┐  │    │ REPLICA  │
    │  node1   │──┤    └──────────┘
    │ PRIMARY  │  │    ┌──────────┐
    └──────────┘  └───>│  node3   │
                       │ REPLICA  │
                       └──────────┘
```

- Kedua replica langsung mereplikasi dari primary
- Failover: node dengan LSN tertinggi dipromosikan

> **Multi-master via pglogical.** Topologi mm-* memakai extension **pglogical**
> (PGDG apt, pure extension — tanpa patch PostgreSQL) untuk active-active sejati.
> Semua node menerima write bersamaan; konflik diselesaikan otomatis (`last_update_wins`
> berbasis commit timestamp). Routing: HAProxy `roundrobin` ke semua node + PgBouncer
> `session` mode. Tiap node = Patroni scope sendiri (active-active menggantikan
> failover intra-node).

### Master-Master Ring (`mm-ring`)

```
                pglogical cascading ring (relay)
    Write node1 → node2 → node3 → (kembali ke node1, di-drop)
    ┌──────────┐  sub   ┌──────────┐
    │  node1   │──────► │  node2   │
    │ PRIMARY  │        │ PRIMARY  │
    └──────────┘        └────┬─────┘
         ▲                   │ sub (relay)
         │ sub (relay)       ▼
         │              ┌──────────┐
         └──────────────│  node3   │
                        │ PRIMARY  │
                        └──────────┘
```

- 3 subscription cascading; pglogical me-relay changeset mengelilingi ring,
  origin-tracking mencegah loop tak-terhingga (yang mustahil di native).
- Propagasi multi-hop → lag ke node terjauh lebih tinggi dibanding triangle.

### Master-Master Triangle (`mm-triangle`)

```
            pglogical full-mesh (forward_origins='{}')
    Write di node mana pun → langsung ke 2 node lain
    ┌──────────┐<──────────>┌──────────┐
    │  node1   │            │  node2   │
    │ PRIMARY  │            │ PRIMARY  │
    └──────────┘            └──────────┘
         ^   ^                 ^   ^
         │    └───────┬────────┘   │
         v            v            v
              ┌──────────┐
              │  node3   │
              │ PRIMARY  │
              └──────────┘
```

- 6 subscription channel (tiap node subscribe langsung dari 2 node lain).
- Konvergensi tercepat (tanpa multi-hop), redundansi maksimal.

Dokumentasi detail: [`docs/architecture/`](docs/architecture/) · Bukti active-active:
`scripts/failover/verify_multiwriter.py`

---

## 15. Struktur Direktori

```
HA-Cluster/
├── ansible/                           # Otomasi infrastruktur
│   ├── ansible.cfg                    # Konfigurasi Ansible
│   ├── inventory/
│   │   ├── hosts.yml                  # Definisi semua host
│   │   ├── group_vars/
│   │   │   ├── all.yml                # Variabel global
│   │   │   ├── db_nodes.yml           # Variabel DB nodes
│   │   │   ├── core_node.yml          # Variabel core node
│   │   │   └── monitoring_node.yml    # Variabel monitoring node
│   │   └── host_vars/                 # Variabel per-host
│   ├── vault/
│   │   └── secrets.yml                # Secret terenkripsi
│   ├── playbooks/
│   │   ├── deploy.yml                 # Main deployment playbook
│   │   ├── seed_data.yml              # Seed data test
│   │   ├── verify_cluster.yml         # Verifikasi cluster
│   │   ├── switch_topology.yml        # Switch topologi
│   │   └── reset_topology.yml         # Full reset
│   └── roles/                         # Ansible roles
│       ├── common/                    # Setup dasar sistem
│       ├── database_cluster/          # etcd + PostgreSQL + Patroni
│       ├── streaming_replication/     # Replikasi MS topologi
│       ├── logical_replication/       # Replikasi MM topologi
│       ├── loadbalancer/              # HAProxy + Exporters
│       ├── monitoring_stack/          # Prometheus + Grafana + Pushgateway + Nginx
│       ├── tcexam/                    # Aplikasi TCExam
│       ├── tcexam_seeder/             # Seeder TCEXAM
│       └── topology_switcher/         # Switching topologi
├── k6/                                # Load testing
│   ├── config/                        # Konfigurasi environment & scenario
│   ├── helpers/                       # Helper: auth, exam workflow, metrics
│   ├── scenarios/                     # baseline.js, failover.js, stress.js
│   ├── workflows/                     # exam_workflow.js
│   ├── thresholds.js                  # Definisi threshold global
│   └── run.sh                         # Script runner
├── scripts/
│   ├── seeder/                        # Python Faker data generator
│   ├── reporting/                     # Analisis & laporan
│   ├── failover/                      # Inject failure + RTO recorder
│   └── utils/                         # Utility scripts
├── grafana/
│   ├── dashboards/                    # 4 dashboard JSON
│   └── provisioning/                  # Datasource + dashboard provisioning
├── prometheus/
│   ├── prometheus.yml                 # Konfigurasi scrape
│   └── rules/                         # Alert + recording rules
├── docs/
│   ├── architecture/                  # Dokumentasi per topologi
│   ├── runbook/                       # Panduan operasional
│   └── results/                       # Hasil test (baseline/failover/stress)
├── README.md                          # Dokumen ini
├── Makefile                           # Shortcut perintah
├── .gitignore                         # File yang diabaikan git
├── .vault-password                    # Password Ansible Vault
```

---

## 16. Port & Endpoint Referensi

### Port yang Digunakan

| Port | Service | Node | Protokol |
|---|---|---|---|
| 5432 | PostgreSQL | node1/2/3 | TCP |
| 8008 | Patroni REST API | node1/2/3 | HTTP |
| 2379 | etcd client | node1/2/3 | HTTP |
| 2380 | etcd peer | node1/2/3 | HTTP |
| 5000 | HAProxy PostgreSQL R/W | core | TCP |
| 5001 | HAProxy PostgreSQL R/O | core | TCP |
| 7000 | HAProxy Stats | core | HTTP |
| 80 | HTTP (TCExam, Nginx) | core | HTTP |
| 443 | HTTPS (future) | core | TCP |
| 9090 | Prometheus | monitoring | HTTP |
| 3000 | Grafana | monitoring | HTTP |
| 9091 | Pushgateway | monitoring | HTTP |
| 9100 | Node Exporter | node1/2/3, core | HTTP |
| 9187 | Postgres Exporter | node1/2/3 | HTTP |
| 9101 | HAProxy Exporter | core | HTTP |

### Endpoint Publik (Port 80 di core)

| Endpoint | Service | Keterangan |
|---|---|---|
| `/` | TCExam Public | Halaman peserta ujian |
| `/admin/code/index.php` | TCExam Admin | Login panel admin |
| `/haproxy/` | HAProxy Stats | Status backend R/W dan R/O |

**Catatan Monitoring:**
- Grafana dan Prometheus diakses **langsung** melalui monitoring VM (`http://monitoring.byannurcahyo.my.id/`)
- Exporters di node1/2/3 di-scrape langsung oleh Prometheus (port 9100, 9187 accessible dari monitoring VM)
- Core node (HAProxy, TCExam) push metrics ke Pushgateway di monitoring VM karena port exporter tidak accessible dari luar (firewall provider)

### Patroni REST API Endpoint

| Endpoint | Method | Response 200 Berarti |
|---|---|---|
| `/primary` | GET | Node adalah primary |
| `/replica` | GET | Node adalah replica |
| `/health` | GET | PostgreSQL berjalan |
| `/patroni` | GET | Status lengkap (JSON) |
| `/cluster` | GET | Topologi cluster (JSON) |
| `/metrics` | GET | Prometheus metrics |

---

## 17. Troubleshooting

### Patroni Tidak Start

```bash
# Cek log Patroni
ssh root@node1.byannurcahyo.my.id "journalctl -u patroni -n 50 --no-pager"

# Cek status etcd
ssh root@node1.byannurcahyo.my.id "ETCDCTL_API=3 etcdctl endpoint health"

# Restart Patroni
ssh root@node1.byannurcahyo.my.id "systemctl restart patroni"
```

### Replication Lag Tinggi

```bash
# Cek lag pada replica
ssh root@node2.byannurcahyo.my.id "sudo -u postgres psql -c \
  \"SELECT EXTRACT(EPOCH FROM (now() - pg_last_xact_replay_timestamp())) AS lag;\""

# Cek pg_stat_replication pada primary
ssh root@node1.byannurcahyo.my.id "sudo -u postgres psql -c \
  \"SELECT application_name, state, sent_lsn, replay_lsn, \
   pg_wal_lsn_diff(sent_lsn, replay_lsn) AS lag_bytes FROM pg_stat_replication;\""
```

### HAProxy Tidak Routing ke Backend

```bash
# Cek HAProxy status
curl -s http://core.byannurcahyo.my.id:7000/\;csv | column -t -s,

# Cek log HAProxy
ssh root@core.byannurcahyo.my.id "journalctl -u haproxy -n 30 --no-pager"

# Test health check manual
curl -s http://node1.byannurcahyo.my.id:8008/primary
```

### TCExam Tidak Bisa Konek ke Database

```bash
# Test koneksi via HAProxy
ssh root@core.byannurcahyo.my.id \
  "psql -h 127.0.0.1 -p 5000 -U postgres -d tcexam -c 'SELECT 1;'"

# Cek config TCExam
ssh root@core.byannurcahyo.my.id "cat /var/www/tcexam/shared/config/cp_db_config.php"
```

### Ansible Playbook Gagal

```bash
# Jalankan dengan verbose mode
cd ansible
ansible-playbook playbooks/site.yml -e "topology=ms-ring" \
  --vault-password-file ../.vault-password -vvv

# Jalankan hanya tag tertentu
ansible-playbook playbooks/deploy_db.yml -e "topology=ms-ring" \
  --vault-password-file ../.vault-password --tags "patroni"
```

### etcd Cluster Split Brain

```bash
# Cek member list
ssh root@node1.byannurcahyo.my.id \
  "ETCDCTL_API=3 etcdctl member list --write-out=table"

# Cek endpoint status
ssh root@node1.byannurcahyo.my.id \
  "ETCDCTL_API=3 etcdctl endpoint status --cluster --write-out=table"
```

### Reset Total (Nuclear Option)

Jika semua upaya gagal, lakukan reset total:

```bash
make reset TOPOLOGY=ms-ring
```

Ini akan menghapus semua data PostgreSQL, membersihkan etcd, dan memulai dari awal.

---

## Target Metrik Penelitian

| Metrik | Target | Deskripsi |
|---|---|---|
| Response Time p95 | <= 1000ms | Latency 95th percentile |
| Throughput | >= 500 TPS | Transaksi per detik |
| Error Rate | <= 0.5% | Persentase request gagal |
| RTO (Master-Slave) | <= 30 detik | Recovery Time Objective |
| RTO (Master-Master) | <= 5 detik | Recovery Time Objective |
| RPO | <= 1000 transaksi | Recovery Point Objective |
| Replication Lag (MS) | <= 100ms | Lag replikasi streaming |
| Replication Lag (MM) | <= 200ms | Lag replikasi logical |
---