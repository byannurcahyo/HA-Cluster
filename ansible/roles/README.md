# Ansible Roles - Struktur Folder
## Berikut roles yang digunakan dalam deployment:

1. **`common/`** - Base system setup
   - Firewall configuration (UFW)
   - Kernel parameter tuning
   - Essential packages
   - System timezone & locale

2. **`database_cluster/`** 
   - Instalasi dan konfigurasi etcd cluster
   - PostgreSQL 17 installation via pgdg repository
   - Patroni setup untuk high availability

3. **`streaming_replication/`** - Master-Slave (Physical Replication)
   - Primary-standby setup untuk `ms-ring` / `ms-triangle`
   - Replication slots management
   - Patroni configuration untuk streaming replication

4. **`pglogical_replication/`** - Master-Master (pglogical, active-active)
   - Engine pglogical (PGDG apt, pure extension — bukan native logical replication,
     bukan Spock/pgEdge yang butuh PostgreSQL di-patch)
   - Subscription mesh (`mm-triangle`) / cascading ring (`mm-ring`)
   - Conflict resolution `last_update_wins` + `track_commit_timestamp=on`
   - Loop prevention via `forward_origins` (mesh `'{}'`, ring relay `'{all}'`)
   - CATATAN: role lama `logical_replication/` (native logical replication) sudah
     DEPRECATED dan digantikan role ini.

5. **`monitoring_stack/`**
   - Prometheus metrics collection
   - Grafana dashboards & datasource provisioning
   - Pushgateway untuk metrics dari server yang di-firewall
   - Nginx reverse proxy untuk `/grafana`, `/prometheus`, `/haproxy`
   - **~500 lines** dengan penjelasan WHY setiap keputusan

6. **`tcexam/`** 
   - TCExam Application Deployment
   - PHP 8.2-FPM installation & tuning
   - Nginx web server configuration
   - TCExam application setup
   - Database initialization

7. **`tcexam_seeder/`** 
   - Data Seeding
   - Python seeder deployment
   - 59 Soal 
   - 1,000+ users

8. **`loadbalancer/`** 
   - HAProxy load balancer (read-write / read-only pools)
   - Node exporter (system metrics)
   - PostgreSQL exporter (database metrics)
   - HAProxy exporter (load balancer metrics)
   - Push metrics script untuk Pushgateway

9. **`topology_switcher/`** 
   - Topology Switching Logic
   - Replication reconfiguration
   - Patroni scope changes
   - HAProxy backend updates

---