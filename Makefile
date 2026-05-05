# =============================================================================
# PostgreSQL Cluster Topology Evaluation — Makefile
# =============================================================================
# Usage:
#   make deploy TOPOLOGY=ms-ring
#   make switch TOPOLOGY=ms-triangle
#   make test TOPOLOGY=ms-ring SCENARIO=baseline VUS=1000

.PHONY: deploy deploy-db deploy-monitoring deploy-app switch seed verify reset clean-testdata test report help

TOPOLOGY ?= ms-ring
SCENARIO ?= baseline
VUS ?= 1000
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

switch: ## Switch cluster topology
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/switch_topology.yml -e "topology=$(TOPOLOGY)" $(VAULT_ARGS)

seed: ## Seed TCExam test data
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/seed_data.yml -e "topology=$(TOPOLOGY)" $(VAULT_ARGS)

verify: ## Verify cluster health
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/verify_cluster.yml -e "topology=$(TOPOLOGY)" $(VAULT_ARGS)

reset: ## Full reset and re-init topology
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/reset_topology.yml -e "topology=$(TOPOLOGY)" $(VAULT_ARGS)

test: clean-testdata ## Run K6 load test. Baseline: make test VUS=1000 (50m total, 30 soal, think 15-75s)
	cd k6 && ./run.sh --topology $(TOPOLOGY) --scenario $(SCENARIO) --vus $(VUS) $(K6_ARGS)

clean-testdata: ## Truncate leftover test sessions/logs from previous runs
	ssh -i ~/.ssh/id_ed25519 -o StrictHostKeyChecking=no root@152.42.204.161 \
	  "PGPASSWORD='Ooyaeboo7nahphog' psql -h 127.0.0.1 -p 5000 -U tcexam -d tcexam -c \"TRUNCATE TABLE tce_tests_logs_answers CASCADE; TRUNCATE TABLE tce_tests_logs CASCADE; TRUNCATE TABLE tce_sessions CASCADE; UPDATE tce_tests_users SET testuser_status=0 WHERE testuser_status IN (1,3);\""

clean-alldata: ## ⚠️  DANGEROUS: Reset ALL test data including pre-registrations (requires make reset after)
	ssh -i ~/.ssh/id_ed25519 -o StrictHostKeyChecking=no root@152.42.204.161 \
	  "PGPASSWORD='Ooyaeboo7nahphog' psql -h 127.0.0.1 -p 5000 -U tcexam -d tcexam -c \"TRUNCATE TABLE tce_tests_logs_answers RESTART IDENTITY CASCADE; TRUNCATE TABLE tce_tests_logs RESTART IDENTITY CASCADE; TRUNCATE TABLE tce_tests_users RESTART IDENTITY CASCADE; TRUNCATE TABLE tce_sessions RESTART IDENTITY CASCADE;\""

report: ## Generate analysis report
	./venv_reporting/bin/python3 -m scripts.reporting.main --topology $(TOPOLOGY)

failover-inject: ## Inject failure on primary
	cd scripts/failover && bash inject_failure.sh node1

failover-monitor: ## Monitor for recovery and record RTO
	cd scripts/failover && bash record_rto.sh $$(date +%s)

consistency-check: ## Check data consistency across nodes
	cd scripts/failover && python3 verify_consistency.py

status: ## Quick cluster status
	cd scripts/utils && bash cluster_status.sh

mm-mode: ## Switch MM write mode: make mm-mode TOPOLOGY=mm-ring MODE=multi-writer
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/switch_mm_mode.yml -e "topology=$(TOPOLOGY) mm_write_mode=$(MODE)" $(VAULT_ARGS)

lint: ## Lint Ansible playbooks
	cd $(ANSIBLE_DIR) && ansible-lint playbooks/ roles/

ping: ## Test connectivity to all nodes
	cd $(ANSIBLE_DIR) && ansible all -m ping $(VAULT_ARGS)
