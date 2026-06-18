"""Collector for k6 NDJSON output files."""

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


class K6Collector:
    """Parse and extract metrics from k6 NDJSON output files."""

    def __init__(self, results_dir: str) -> None:
        self.results_dir = Path(results_dir)

    def find_latest_file(self, topology: str) -> Path | None:
        """Find the most recent k6 result file for a topology.

        Args:
            topology: Topology name (e.g. ``ms-ring``).

        Returns:
            Path to the latest JSON file, or None if not found.
        """
        pattern = f"{topology}_*.json"
        files = sorted(
            [f for f in self.results_dir.glob(pattern)
             if '_consistency_' not in f.name],
            key=lambda p: p.stat().st_mtime,
        )
        return files[-1] if files else None

    def parse_json_output(self, filepath: str) -> pd.DataFrame:
        """Parse a k6 NDJSON output file into a DataFrame of aggregated metrics.

        K6 ``--out json`` writes one JSON object per line. Each object has:
        ``type`` (Point, Rate, Counter, Gauge), ``metric`` (name),
        ``data`` (value, time, tags).

        Returns:
            DataFrame with columns: metric, type, avg, min, max, med,
            p(90), p(95), p(99), count, rate.
        """
        path = Path(filepath)
        if not path.exists():
            return pd.DataFrame()

        point_values: dict[str, list[float]] = defaultdict(list)
        rate_values: dict[str, list[float]] = defaultdict(list)
        counter_counts: dict[str, int] = defaultdict(int)
        gauge_values: dict[str, list[float]] = defaultdict(list)

        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue

                metric_name = obj.get("metric", "")
                obj_type = obj.get("type", "")
                if obj_type == "Metric":
                    continue
                data = obj.get("data", {})
                if not isinstance(data, dict):
                    continue
                value = data.get("value")

                if value is None:
                    continue

                if obj_type == "Point":
                    point_values[metric_name].append(float(value))
                elif obj_type == "Rate":
                    rate_values[metric_name].append(float(value))
                elif obj_type == "Counter":
                    counter_counts[metric_name] += 1
                elif obj_type == "Gauge":
                    gauge_values[metric_name].append(float(value))

        rows: list[dict[str, Any]] = []

        for metric_name in sorted(point_values.keys()):
            vals = point_values[metric_name]
            if not vals:
                continue
            arr = np.array(vals)
            rows.append({
                "metric": metric_name,
                "type": "trend",
                "avg": float(np.mean(arr)),
                "min": float(np.min(arr)),
                "max": float(np.max(arr)),
                "med": float(np.median(arr)),
                "p(90)": float(np.percentile(arr, 90)),
                "p(95)": float(np.percentile(arr, 95)),
                "p(99)": float(np.percentile(arr, 99)),
                "count": len(vals),
                "rate": float(np.mean(arr)),
            })

        for metric_name in sorted(rate_values.keys()):
            vals = rate_values[metric_name]
            if not vals:
                continue
            rows.append({
                "metric": metric_name,
                "type": "rate",
                "rate": float(np.mean(vals)),
                "count": len(vals),
            })

        for metric_name in sorted(counter_counts.keys()):
            rows.append({
                "metric": metric_name,
                "type": "counter",
                "count": counter_counts[metric_name],
            })

        for metric_name in sorted(gauge_values.keys()):
            vals = gauge_values[metric_name]
            if not vals:
                continue
            arr = np.array(vals)
            rows.append({
                "metric": metric_name,
                "type": "gauge",
                "avg": float(np.mean(arr)),
                "min": float(np.min(arr)),
                "max": float(np.max(arr)),
                "count": len(vals),
            })

        return pd.DataFrame(rows)

    def get_latency_percentiles(self, data: pd.DataFrame) -> dict[str, float]:
        """Extract p50, p95, and p99 latency from parsed k6 data."""
        if data.empty:
            return {"p50": 0.0, "p95": 0.0, "p99": 0.0}

        http_dur = data.loc[data["metric"] == "http_req_duration"]
        if http_dur.empty:
            return {"p50": 0.0, "p95": 0.0, "p99": 0.0}

        row = http_dur.iloc[0]
        return {
            "p50": float(row.get("med", 0.0)),
            "p95": float(row.get("p(95)", 0.0)),
            "p99": float(row.get("p(99)", row.get("p(95)", 0.0))),
        }

    def get_throughput(self, data: pd.DataFrame) -> float:
        """Calculate throughput (requests per second) from k6 data."""
        if data.empty:
            return 0.0
        http_reqs = data.loc[data["metric"] == "http_reqs"]
        if http_reqs.empty:
            return 0.0
        return float(http_reqs.iloc[0].get("rate", 0.0))

    def get_error_rate(self, data: pd.DataFrame) -> float:
        """Calculate the error rate from k6 data."""
        if data.empty:
            return 0.0
        http_failures = data.loc[data["metric"] == "http_req_failed"]
        if http_failures.empty:
            return 0.0
        return float(http_failures.iloc[0].get("rate", 0.0))
