# ADR 0008: Scrape the core node directly; Pushgateway is supplemental

- **Status:** Accepted
- **Date:** 2026-06-17

## Context

An earlier design narrative assumed the core node sat **behind a firewall** and
could only push metrics out via Pushgateway. That is no longer accurate: the
core node's UFW rules open the exporter ports (`node_exporter` on 9100,
`haproxy_exporter` on 9101), so Prometheus can scrape them directly.

## Decision

Prometheus scrapes the core node's exporters **directly** (`core_node_exporter`
and `core_haproxy_exporter` scrape jobs). Pushgateway is retained as a
**supplemental** push path for ad-hoc / batch-pushed metrics, not as the
primary collection mechanism for core.

## Consequences

- **Positive:** Simpler, lower-latency metrics collection; standard pull model
  for all nodes; no dependency on a long-lived Pushgateway for core telemetry.
- **Negative:** Core's exporter ports (9100/9101) must remain open to the
  monitoring node — an explicit firewall dependency captured in
  `core_firewall_ports`.
- **Neutral:** Pushgateway stays installed for any component that cannot be
  scraped (e.g. ephemeral push-only exporters); `honor_labels: true` is set on
  its scrape config.

## Supporting files

- `ansible/inventory/group_vars/core_node.yml` — `core_firewall_ports` opens
  `node_exporter_port` and `haproxy_exporter_port`
- `ansible/roles/monitoring_stack/templates/prometheus.yml.j2` —
  `core_node_exporter`, `core_haproxy_exporter`, and `pushgateway` scrape jobs
  (this template is the deployed source of truth; the top-level
  `prometheus/prometheus.yml` is a stale reference)
