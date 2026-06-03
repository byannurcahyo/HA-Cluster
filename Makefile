# =============================================================================
# PostgreSQL Cluster Topology Evaluation — Makefile
# =============================================================================
# Usage:
#   make test TOPOLOGY=ms-ring SCENARIO=baseline VUS=1000
#   make test TOPOLOGY=ms-ring SCENARIO=smoke
#   make test TOPOLOGY=ms-ring SCENARIO=failover VUS=1000 INJECT_AT=20
#   make test TOPOLOGY=ms-ring SCENARIO=failover-smoke

.PHONY: deploy deploy-db deploy-monitoring deploy-app switch seed verify reset clean-testdata test report help failover-inject failover-monitor consistency-check status mm-mode lint ping

TOPOLOGY ?= ms-ring
SCENARIO ?= baseline
INJECT_NODE ?= auto
K6_ARGS ?=
VAULT_ARGS = --vault-password-file .vault-password
ANSIBLE_DIR = ansible
PLAYBOOK_DIR = $(ANSIBLE_DIR)/playbooks

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

deploy: ## Full deployment (all components)
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/deploy.yml -e "topology=$(TOPOLOGY)" $(VAULT_ARGS)

deploy-db: ## Deploy database cluster only
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/deploy.yml -e "topology=$(TOPOLOGY)" $(VAULT_ARGS) --tags database,replication

deploy-monitoring: ## Deploy monitoring stack only
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/deploy.yml $(VAULT_ARGS) --tags monitoring

deploy-app: ## Deploy TCExam application only (includes PgBouncer)
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/deploy.yml -e "topology=$(TOPOLOGY)" $(VAULT_ARGS) --tags tcexam,loadbalancer,pgbouncer

switch: ## Switch cluster topology. make switch TOPOLOGY=mm-triangle MODE=multi-writer
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/switch_topology.yml -e "topology=$(TOPOLOGY)" $(VAULT_ARGS)
ifdef MODE
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/switch_mm_mode.yml -e "topology=$(TOPOLOGY) mm_write_mode=$(MODE)" $(VAULT_ARGS)
endif

seed: ## Seed TCExam test data
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/seed_data.yml -e "topology=$(TOPOLOGY)" $(VAULT_ARGS)

verify: ## Verify cluster health
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/verify_cluster.yml -e "topology=$(TOPOLOGY)" $(VAULT_ARGS)

reset: ## Full reset and re-init topology. MM auto-deploys as multi-writer. Override: MODE=single-writer
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/reset_topology.yml -e "topology=$(TOPOLOGY)$(if $(MODE), mm_write_mode=$(MODE),)" $(VAULT_ARGS)

test: clean-testdata ## Run K6 load test. make test SCENARIO=failover VUS=1000 INJECT_AT=20
	cd k6 && ./run.sh --topology $(TOPOLOGY) --scenario $(SCENARIO) $(if $(VUS),--vus $(VUS)) --inject-at "$(INJECT_AT)" --inject-node $(INJECT_NODE) $(K6_ARGS)

clean-testdata: ## Truncate leftover test sessions/logs from previous runs
	@for node_ip in 43.156.180.191 43.128.114.167 101.32.168.243; do \
	  echo "Cleaning test data on $$node_ip..."; \
	  ssh -i ~/.ssh/id_ed25519 -o StrictHostKeyChecking=no root@$$node_ip \
	    "PGPASSWORD='Ooyaeboo7nahphog' psql -h 127.0.0.1 -p 5432 -U tcexam -d tcexam -c \"TRUNCATE TABLE tce_tests_logs_answers CASCADE; TRUNCATE TABLE tce_tests_logs CASCADE; TRUNCATE TABLE tce_sessions CASCADE; TRUNCATE TABLE tce_tests_users CASCADE; TRUNCATE TABLE tce_testuser_stat CASCADE;\"" 2>/dev/null || true; \
	done

clean-alldata: ## ⚠️  DANGEROUS: Reset ALL test data including pre-registrations (requires make reset after)
	@for node_ip in 43.156.180.191 43.128.114.167 101.32.168.243; do \
	  echo "Cleaning ALL data on $$node_ip..."; \
	  ssh -i ~/.ssh/id_ed25519 -o StrictHostKeyChecking=no root@$$node_ip \
	    "PGPASSWORD='Ooyaeboo7nahphog' psql -h 127.0.0.1 -p 5432 -U tcexam -d tcexam -c \"TRUNCATE TABLE tce_tests_logs_answers RESTART IDENTITY CASCADE; TRUNCATE TABLE tce_tests_logs RESTART IDENTITY CASCADE; TRUNCATE TABLE tce_tests_users RESTART IDENTITY CASCADE; TRUNCATE TABLE tce_testuser_stat RESTART IDENTITY CASCADE; TRUNCATE TABLE tce_sessions RESTART IDENTITY CASCADE;\"" 2>/dev/null || true; \
	done

report: ## Generate analysis report. make report TOPOLOGY=ms-ring SCENARIO=failover
	@if [ ! -d venv_reporting ]; then echo "Creating venv_reporting..." && python3 -m venv venv_reporting && ./venv_reporting/bin/pip install -q -r scripts/reporting/requirements.txt; fi
	PYTHONPATH=. ./venv_reporting/bin/python3 -m scripts.reporting.main --topology $(TOPOLOGY) --scenario $(SCENARIO)

failover-inject: ## Inject failure on node (default: auto). make failover-inject INJECT_NODE=node2 TOPOLOGY=mm-ring
	cd scripts/failover && bash auto_inject.sh 0 $(INJECT_NODE) $(TOPOLOGY)

failover-monitor: ## Monitor for recovery and record RTO. make failover-monitor TOPOLOGY=mm-ring INJECT_NODE=node1
	cd scripts/failover && bash record_rto.sh $$(date +%s) $(INJECT_NODE) $(TOPOLOGY)

consistency-check: ## Check data consistency across nodes. make consistency-check TOPOLOGY=mm-ring
	cd scripts/failover && ../../venv_reporting/bin/python3 verify_consistency.py --topology $(TOPOLOGY)

status: ## Quick cluster status
	cd scripts/utils && bash cluster_status.sh

mm-mode: ## Switch MM write mode: make mm-mode TOPOLOGY=mm-ring MODE=multi-writer
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/switch_mm_mode.yml -e "topology=$(TOPOLOGY) mm_write_mode=$(MODE)" $(VAULT_ARGS)

lint: ## Lint Ansible playbooks
	cd $(ANSIBLE_DIR) && ansible-lint playbooks/ roles/

ping: ## Test connectivity to all nodes
	cd $(ANSIBLE_DIR) && ansible all -m ping $(VAULT_ARGS)
