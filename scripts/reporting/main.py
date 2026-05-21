#!/usr/bin/env python3
"""Reporting pipeline orchestrator for HA-Cluster benchmarking results.

Usage examples::

    # Full pipeline for a specific topology
    python -m scripts.reporting.main --topology ms-ring \\
        --scenario failover --start-time 2025-01-01T00:00:00 \\
        --end-time 2025-01-01T01:00:00

    # All topologies, export only
    python -m scripts.reporting.main --all --export-only

    # Generate charts from existing results
    python -m scripts.reporting.main --topology mm-triangle --charts-only
"""

from __future__ import annotations

import argparse
import sys
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from scripts.reporting.config import (
    OUTPUT_DIR,
    PROMETHEUS_URL,
    RESULTS_DIR,
    TOPOLOGY_NAMES,
)
from scripts.reporting.collectors.prometheus_collector import PrometheusCollector
from scripts.reporting.collectors.k6_collector import K6Collector
from scripts.reporting.collectors.failover_log_collector import FailoverLogCollector
from scripts.reporting.analyzers.rto_analyzer import RTOAnalyzer
from scripts.reporting.analyzers.rpo_analyzer import RPOAnalyzer
from scripts.reporting.analyzers.replication_lag_analyzer import ReplicationLagAnalyzer
from scripts.reporting.analyzers.throughput_analyzer import ThroughputAnalyzer
from scripts.reporting.analyzers.consistency_analyzer import ConsistencyAnalyzer
from scripts.reporting.visualizers.topology_comparison import (
    plot_latency_comparison,
    plot_rto_comparison,
    plot_throughput_comparison,
)
from scripts.reporting.visualizers.timeline_chart import plot_failover_timeline
from scripts.reporting.visualizers.heatmap import plot_metric_heatmap
from scripts.reporting.exporters.csv_exporter import export_results
from scripts.reporting.exporters.pdf_report import generate_report


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="HA-Cluster reporting pipeline orchestrator",
    )
    parser.add_argument(
        "--topology",
        choices=TOPOLOGY_NAMES,
        help="Topology to analyse (omit for --all).",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        default=False,
        help="Run the pipeline for every topology.",
    )
    parser.add_argument(
        "--scenario",
        choices=["baseline", "stress", "failover", "failover-smoke"],
        default="failover",
        help="Test scenario (default: failover).",
    )
    parser.add_argument(
        "--start-time",
        type=str,
        default=None,
        help="ISO-8601 start time for Prometheus queries.",
    )
    parser.add_argument(
        "--end-time",
        type=str,
        default=None,
        help="ISO-8601 end time for Prometheus queries.",
    )
    parser.add_argument(
        "--prometheus-url",
        type=str,
        default=PROMETHEUS_URL,
        help=f"Prometheus base URL (default: {PROMETHEUS_URL}).",
    )
    parser.add_argument(
        "--export-only",
        action="store_true",
        default=False,
        help="Skip collection/analysis; only export from cached data.",
    )
    parser.add_argument(
        "--charts-only",
        action="store_true",
        default=False,
        help="Only generate visualisations from existing results.",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(OUTPUT_DIR),
        help=f"Output directory for reports (default: {OUTPUT_DIR}).",
    )
    return parser.parse_args(argv)


# ------------------------------------------------------------------
# Pipeline steps
# ------------------------------------------------------------------

def collect(
    topology: str,
    scenario: str,
    start: datetime,
    end: datetime,
    prometheus_url: str,
) -> dict[str, Any]:
    """Run all collectors and return raw data."""
    print(f"[collect] topology={topology} scenario={scenario}")

    collected: dict[str, Any] = {}

    try:
        prom = PrometheusCollector(prometheus_url)
        collected["replication_lag"] = prom.get_replication_lag(start, end)
        collected["node_metrics"] = prom.get_node_metrics(start, end)
        collected["patroni_metrics"] = prom.get_patroni_metrics(start, end)
        print("  [+] Prometheus metrics collected")
    except Exception as exc:
        print(f"  [!] Prometheus collection failed: {exc}")
        print("  [!] Continuing without Prometheus metrics...")

    k6 = K6Collector(str(RESULTS_DIR / scenario))
    k6_file = k6.find_latest_file(topology)
    if k6_file:
        collected["k6_data"] = k6.parse_json_output(str(k6_file))
        print(f"  [+] k6 data loaded from {k6_file}")
    else:
        print(f"  [!] k6 file not found for topology={topology} in {RESULTS_DIR / scenario}")

    failover_log = FailoverLogCollector()
    failover_file = failover_log.find_latest_file(str(RESULTS_DIR), topology, scenario)
    if failover_file:
        collected["failover_log"] = failover_log.parse_failover_log(str(failover_file))
        print(f"  [+] Failover log loaded from {failover_file}")
    else:
        print(f"  [!] Failover log not found for topology={topology}")

    return collected


def analyze(topology: str, collected: dict[str, Any]) -> dict[str, Any]:
    """Run all analyzers on collected data."""
    print(f"[analyze] topology={topology}")
    results: dict[str, Any] = {"topology": topology}

    if "failover_log" in collected:
        rto_analyzer = RTOAnalyzer()
        results["rto"] = rto_analyzer.analyze(topology, collected["failover_log"])
        print(f"  [+] RTO: {results['rto'].get('rto_seconds')}s")

    if "replication_lag" in collected:
        lag_analyzer = ReplicationLagAnalyzer()
        results["replication_lag"] = lag_analyzer.analyze(collected["replication_lag"])
        print(f"  [+] Replication lag median: {results['replication_lag'].get('median')}s")

    if "k6_data" in collected:
        tp_analyzer = ThroughputAnalyzer()
        results["throughput"] = tp_analyzer.analyze(collected["k6_data"])
        print(f"  [+] TPS: {results['throughput'].get('tps')}")

    if "k6_data" in collected:
        k6 = K6Collector(str(RESULTS_DIR))
        results["latency"] = k6.get_latency_percentiles(collected["k6_data"])
        print(f"  [+] Latency p95: {results['latency'].get('p95')}ms")

    if "k6_data" in collected and not collected["k6_data"].empty:
        df = collected["k6_data"]
        custom_metrics = {}
        for metric_name in ["login_latency", "read_latency", "write_latency",
                            "error_rate", "read_success_rate", "write_success_rate"]:
            row = df.loc[df["metric"] == metric_name]
            if not row.empty:
                r = row.iloc[0]
                custom_metrics[metric_name] = {
                    "avg": r.get("avg", 0.0),
                    "p95": r.get("p(95)", 0.0),
                    "rate": r.get("rate", 0.0),
                    "count": r.get("count", 0),
                }
        if custom_metrics:
            results["custom_metrics"] = custom_metrics
            print(f"  [+] Custom metrics: {list(custom_metrics.keys())}")

    return results


def visualize(all_results: dict[str, Any], output_dir: str) -> None:
    """Generate charts from analysis results.

    Args:
        all_results: Mapping of ``topology -> analysis results``.
        output_dir:  Directory for saved figures.
    """
    print("[visualize] generating charts")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    # RTO comparison
    rto_data = {t: r["rto"] for t, r in all_results.items() if "rto" in r}
    if rto_data:
        plot_rto_comparison(rto_data, str(out / "rto_comparison.png"))
        print("  [+] rto_comparison.png")

    # Throughput comparison
    tp_data = {t: r["throughput"] for t, r in all_results.items() if "throughput" in r}
    if tp_data:
        plot_throughput_comparison(tp_data, str(out / "throughput_comparison.png"))
        print("  [+] throughput_comparison.png")

    # Latency comparison
    lat_data = {t: r["latency"] for t, r in all_results.items() if "latency" in r}
    if lat_data:
        plot_latency_comparison(lat_data, str(out / "latency_comparison.png"))
        print("  [+] latency_comparison.png")


def export(all_results: dict[str, Any], output_dir: str) -> None:
    """Export analysis results to CSV and PDF.

    Args:
        all_results: Mapping of ``topology -> analysis results``.
        output_dir:  Directory for exported files.
    """
    print("[export] writing results")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    # CSV
    for topology, results in all_results.items():
        export_results(results, str(out / "csv" / topology))
    print("  [+] CSV files exported")

    # PDF
    generate_report(all_results, str(out / "ha_cluster_report.pdf"))
    print("  [+] PDF report generated")


# ------------------------------------------------------------------
# Main
# ------------------------------------------------------------------

def main(argv: list[str] | None = None) -> None:
    """Entry point for the reporting pipeline."""
    args = parse_args(argv)

    topologies: list[str] = []
    if args.all:
        topologies = TOPOLOGY_NAMES
    elif args.topology:
        topologies = [args.topology]
    else:
        print("Error: specify --topology or --all", file=sys.stderr)
        sys.exit(1)

    # Parse time window
    start = (
        datetime.fromisoformat(args.start_time).replace(tzinfo=timezone.utc)
        if args.start_time
        else None
    )
    end = (
        datetime.fromisoformat(args.end_time).replace(tzinfo=timezone.utc)
        if args.end_time
        else None
    )

    if start is None or end is None:
        for topo in topologies:
            k6_finder = K6Collector(str(RESULTS_DIR / args.scenario))
            k6_file = k6_finder.find_latest_file(topo)
            if k6_file:
                ts_match = re.search(r'(\d{8}_\d{6})', k6_file.name)
                if ts_match:
                    file_ts = datetime.strptime(ts_match.group(1), "%Y%m%d_%H%M%S")
                    if start is None:
                        start = file_ts.replace(tzinfo=timezone.utc)
                    if end is None:
                        end = start + timedelta(hours=1)
                    break

        if start is None:
            start = datetime.now(tz=timezone.utc) - timedelta(hours=2)
        if end is None:
            end = datetime.now(tz=timezone.utc)

    output_dir = args.output_dir

    # Run pipeline for each topology
    all_results: dict[str, Any] = {}
    for topo in topologies:
        print(f"\n{'='*60}")
        print(f"  Pipeline: {topo} / {args.scenario}")
        print(f"{'='*60}")

        collected = collect(topo, args.scenario, start, end, args.prometheus_url)
        results = analyze(topo, collected)
        all_results[topo] = results

    # Visualise and export
    if not args.export_only:
        visualize(all_results, output_dir)

    export(all_results, output_dir)

    print(f"\nDone. Results written to {output_dir}")


if __name__ == "__main__":
    main()
