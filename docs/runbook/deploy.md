# Deployment Guide

## Prerequisites

1. **Vault password**: Ensure `.vault-password` file exists in the project root with the Ansible Vault decryption password
2. **SSH keys**: SSH access to all nodes must be configured (see `ansible/inventory/hosts.yml`)
3. **Ansible**: Ansible 2.15+ and `ansible-lint` installed on the control machine
4. **Python**: Python 3.10+ on the control machine for reporting scripts

## Step 1: Verify Connectivity

```bash
make ping
```

This runs `ansible all -m ping` to confirm SSH access to all nodes (node1, node2, node3, core, monitoring).

## Step 2: Deploy the Full Stack

```bash
make deploy TOPOLOGY=ms-ring
```

This executes the unified deployment playbook (`ansible/playbooks/deploy.yml`) which runs 9 sequential steps:

1. **Validate Topology** — Ensures topology parameter is valid
2. **Common Setup** — Base system configuration on all nodes (firewall, kernel tuning)
3. **Database Cluster** — PostgreSQL + Patroni + etcd on nodes 1/2/3
4. **Replication Setup** — Streaming (MS) or Logical (MM) replication on nodes 1/2/3
5. **TCExam Application** — Nginx + PHP-FPM + TCExam on core node
6. **Load Balancer** — HAProxy + exporters on core node
7. **Monitoring Stack** — Prometheus + Grafana + Pushgateway + Nginx on separate monitoring node
8. **Data Seeding** — Populate TCExam with Indonesian test data (2,205 users = 2,200 students + 5 admins, 500 questions across 20 subjects)
9. **Verification** — Health checks on all components and deployment summary

**Note**: The Ansible structure has been refactored for simplicity (15 roles → 8 consolidated roles). Monitoring stack is deployed on separate monitoring node to isolate resources from load testing. See `ansible/roles/README.md` for details.

### Deploy Individual Components

You can deploy specific components using Ansible tags:

```bash
# Database cluster only (common + database + replication)
make deploy-db TOPOLOGY=ms-ring

# Monitoring stack only
make deploy-monitoring

# Application only (tcexam + loadbalancer)
make deploy-app TOPOLOGY=ms-ring

# Specific steps using tags
ansible-playbook ansible/playbooks/deploy.yml \
  --tags "common,database" \
  -e "topology=ms-ring"
```

**Available tags**: `common`, `database`, `replication`, `monitoring`, `tcexam`, `loadbalancer`, `seeder`, `verify`

## Step 3: Verify Deployment

```bash
make verify TOPOLOGY=ms-ring
```

Or for a quick status check:

```bash
make status
```

## Step 4: Access Points

### Primary Access URLs

| Service | URL | Purpose |
|---|---|---|
| **Grafana** | `http://monitoring.byannurcahyo.my.id/` | Dashboard & visualization |
| **Prometheus** | `http://monitoring.byannurcahyo.my.id/prometheus/` | Metrics queries |
| **HAProxy Stats** | `http://core.byannurcahyo.my.id:7000/` | Load balancer backend status |
| **TCExam (Student)** | `http://core.byannurcahyo.my.id/` | Student exam portal |
| **TCExam (Admin)** | `http://core.byannurcahyo.my.id/admin/code/index.php` | Admin panel |
| **Patroni API** | `http://nodeN.byannurcahyo.my.id:8008/patroni` | Cluster status per node |

**Credentials:**
- TCExam admin: `admin1` / `password123`
- Grafana admin: `admin` / (check Ansible vault)

### Node Placement

- **Database Cluster**: node1, node2, node3 (PostgreSQL + Patroni + etcd + Exporters)
- **Core Application**: core (HAProxy + TCExam + PHP-FPM + Nginx)
- **Monitoring Stack**: monitoring (Prometheus + Grafana + Pushgateway + Nginx)

**Important Notes:**
- Grafana and Prometheus are accessed **directly** at monitoring VM URLs (not via core)
- Metrics from core node are **pushed** to Pushgateway because core sits behind provider firewall
- Database nodes' metrics are scraped directly by Prometheus (exporters on port 9100, 9187 are accessible)

## Troubleshooting

- **Vault errors**: Verify `.vault-password` contains the correct password
- **SSH failures**: Ensure `~/.ssh/config` or inventory `ansible_ssh_private_key_file` is correct
- **Patroni not starting**: Check etcd connectivity with `etcdctl endpoint health`
- **Replication lag**: Check `make status` or Grafana dashboard for lag metrics
