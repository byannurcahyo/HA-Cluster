# =============================================================================
# PostgreSQL Cluster Topology Evaluation — Makefile
# =============================================================================
# Usage:
#   make test TOPOLOGY=ms-ring SCENARIO=baseline VUS=1000
#   make test TOPOLOGY=ms-ring SCENARIO=baseline VUS=500 DURATION=10
#   make test TOPOLOGY=ms-ring SCENARIO=smoke
#   make test TOPOLOGY=ms-ring SCENARIO=failover VUS=1000 INJECT_AT=20
#   make test TOPOLOGY=ms-ring SCENARIO=failover VUS=100 DURATION=10 INJECT_AT=4

.PHONY: deploy deploy-db deploy-monitoring deploy-app switch seed verify reset clean-testdata test report help failover-inject failover-monitor consistency-check status mm-mode lint ping

TOPOLOGY ?= ms-ring
SCENARIO ?= baseline
INJECT_NODE ?= auto
K6_ARGS ?=
DURATION ?=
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
	cd k6 && ./run.sh --topology $(TOPOLOGY) --scenario $(SCENARIO) $(if $(VUS),--vus $(VUS)) $(if $(DURATION),--duration $(DURATION)) --inject-at "$(INJECT_AT)" --inject-node $(INJECT_NODE) $(K6_ARGS)

DB_NODES := $(shell cd $(ANSIBLE_DIR) && ansible localhost -m debug -a "var=groups['db_nodes']" --list-hosts 2>/dev/null | grep -oP '\d+\.\d+\.\d+\.\d+' | tr '\n' ' ')
PG_TCUSER_PASS := $(shell cd $(ANSIBLE_DIR) && ansible localhost -m debug -a "var=tcexam_db_password" -e "@vault/secrets.yml" --vault-password-file .vault-password 2>/dev/null | grep -oP '(?<="tcexam_db_password": ")[^"]+')

clean-testdata: ## Truncate leftover test data. mm-*: all nodes (replicate_truncate=off); ms-*: primary only (replicas sync via streaming)
	@$(eval DB_IPS := $(shell cd $(ANSIBLE_DIR) && ansible db_nodes -m debug -a "var=ansible_host" --vault-password-file ../.vault-password 2>/dev/null | grep -oP '\d+\.\d+\.\d+\.\d+'))
	@if [ -z "$(DB_IPS)" ]; then echo "ERROR: Could not resolve DB node IPs from Ansible inventory" >&2; exit 1; fi
	@TRUNC_SQL="TRUNCATE TABLE tce_tests_logs_answers, tce_tests_logs, tce_sessions, tce_tests_users, tce_testuser_stat CASCADE;"; \
	case "$(TOPOLOGY)" in \
	  mm-*) \
		echo "========================================"; \
		echo " Cleaning Test Data (mm-*: ALL nodes, superuser; replicate_truncate=off)"; \
		echo "========================================"; \
		echo " Nodes    : $(DB_IPS)"; \
		echo "========================================"; \
		for ip in $(DB_IPS); do \
			echo "Truncating on $$ip ..." && \
			ssh -i ~/.ssh/id_ed25519 -o StrictHostKeyChecking=no root@$$ip \
			  "sudo -u postgres psql -d tcexam -v ON_ERROR_STOP=1 -c \"$$TRUNC_SQL\"" \
			  || { echo "ERROR: truncate failed on $$ip" >&2; exit 1; }; \
		done; \
		echo "OK: All tables truncated on all DB nodes [$(DB_IPS)]" ;; \
	  *) \
		PRIMARY_IP=""; \
		for ip in $(DB_IPS); do \
			HTTP_CODE=$$(curl -s -o /dev/null -w "%{http_code}" --connect-timeout 3 "http://$$ip:8008/primary" 2>/dev/null || echo "000"); \
			if [ "$$HTTP_CODE" = "200" ]; then PRIMARY_IP="$$ip"; break; fi; \
		done; \
		if [ -z "$$PRIMARY_IP" ]; then echo "ERROR: Could not detect primary node via Patroni API" >&2; exit 1; fi; \
		echo "========================================"; \
		echo " Cleaning Test Data (ms-*: PRIMARY only; replicas sync via streaming)"; \
		echo "========================================"; \
		echo " Primary  : $$PRIMARY_IP"; \
		echo "========================================"; \
		echo "Truncating on $$PRIMARY_IP ..." && \
		ssh -i ~/.ssh/id_ed25519 -o StrictHostKeyChecking=no root@$$PRIMARY_IP \
		  "sudo -u postgres psql -d tcexam -v ON_ERROR_STOP=1 -c \"$$TRUNC_SQL\"" \
		  || { echo "ERROR: truncate failed on $$PRIMARY_IP" >&2; exit 1; }; \
		echo "OK: All tables truncated on $$PRIMARY_IP (replicas syncing)" ;; \
	esac
	@echo ""

clean-alldata: ## ⚠️  DANGEROUS: Reset ALL test data including pre-registrations (requires make reset after)
	@$(eval DB_IPS := $(shell cd $(ANSIBLE_DIR) && ansible db_nodes -m debug -a "var=ansible_host" --vault-password-file ../.vault-password 2>/dev/null | grep -oP '\d+\.\d+\.\d+\.\d+'))
	@$(eval TC_PASS := $(shell cd $(ANSIBLE_DIR) && ansible localhost -m debug -a "var=tcexam_db_password" -e "@vault/secrets.yml" --vault-password-file .vault-password 2>/dev/null | grep -oP '(?<="tcexam_db_password": ")[^"]+'))
	@if [ -z "$(DB_IPS)" ]; then echo "ERROR: Could not resolve DB node IPs from Ansible inventory" >&2; exit 1; fi
	@if [ -z "$(TC_PASS)" ]; then echo "ERROR: Could not extract tcexam_db_password from vault" >&2; exit 1; fi
	@PRIMARY_IP=""; \
	for ip in $(DB_IPS); do \
		HTTP_CODE=$$(curl -s -o /dev/null -w "%{http_code}" --connect-timeout 3 "http://$$ip:8008/primary" 2>/dev/null || echo "000"); \
		if [ "$$HTTP_CODE" = "200" ]; then PRIMARY_IP="$$ip"; break; fi; \
	done; \
	if [ -z "$$PRIMARY_IP" ]; then echo "ERROR: Could not detect primary node via Patroni API" >&2; exit 1; fi; \
	echo "========================================"; \
	echo " ⚠️  Cleaning ALL Data (RESTART IDENTITY)"; \
	echo "========================================"; \
	echo " Primary  : $$PRIMARY_IP"; \
	echo " Replicas : sync via streaming replication"; \
	echo " Tables   : ALL runtime tables (sequences reset)"; \
	echo "⚠️  Requires 'make reset' afterward!"; \
	echo "========================================"; \
	echo ""; \
	echo "Truncating all tables on $$PRIMARY_IP..." && \
	ssh -i ~/.ssh/id_ed25519 -o StrictHostKeyChecking=no root@$$PRIMARY_IP \
	  "PGPASSWORD='$(TC_PASS)' psql -h 127.0.0.1 -p 5432 -U tcexam -d tcexam -c \"TRUNCATE TABLE tce_tests_logs_answers RESTART IDENTITY CASCADE; TRUNCATE TABLE tce_tests_logs RESTART IDENTITY CASCADE; TRUNCATE TABLE tce_tests_users RESTART IDENTITY CASCADE; TRUNCATE TABLE tce_testuser_stat RESTART IDENTITY CASCADE; TRUNCATE TABLE tce_sessions RESTART IDENTITY CASCADE;\" 2>&1 | grep -v '^NOTICE:'" && \
	echo "OK: All tables truncated on $$PRIMARY_IP (replicas syncing)" && \
	echo ""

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

mm-mode: ## Switch MM write mode (+ custom writer): make mm-mode TOPOLOGY=mm-ring MODE=single-writer WRITER=node2
	cd $(ANSIBLE_DIR) && ansible-playbook playbooks/switch_mm_mode.yml -e "topology=$(TOPOLOGY) mm_write_mode=$(MODE)$(if $(WRITER), mm_primary_writer_node=$(WRITER),)" $(VAULT_ARGS)

lint: ## Lint Ansible playbooks
	cd $(ANSIBLE_DIR) && ansible-lint playbooks/ roles/

ping: ## Test connectivity to all nodes
	cd $(ANSIBLE_DIR) && ansible all -m ping $(VAULT_ARGS)
