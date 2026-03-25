"""Collector for k6 JSON output files."""

import json
from pathlib import Path
from typing import Any

import pandas as pd


class K6Collector:
    """Parse and extract metrics from k6 JSON summary output."""

    def __init__(self, results_dir: str) -> None:
        """Initialise the collector.

        Args:
            results_dir: Path to the directory containing k6 result files.
        """
        self.results_dir = Path(results_dir)

    def parse_json_output(self, filepath: str) -> pd.DataFrame:
        """Parse a k6 JSON summary file into a DataFrame.

        Args:
            filepath: Path to the k6 JSON output file.

        Returns:
            DataFrame with one row per metric, including columns for
            ``metric``, ``type``, and all statistical values provided by k6
            (``avg``, ``min``, ``max``, ``med``, ``p(90)``, ``p(95)``).
        """
        path = Path(filepath)
        with path.open("r", encoding="utf-8") as fh:
            raw: dict[str, Any] = json.load(fh)

        metrics_section = raw.get("metrics", {})
        rows: list[dict[str, Any]] = []

        for metric_name, metric_data in metrics_section.items():
            metric_type = metric_data.get("type", "unknown")
            values = metric_data.get("values", {})
            row: dict[str, Any] = {
                "metric": metric_name,
                "type": metric_type,
            }
            row.update(values)
            rows.append(row)

        return pd.DataFrame(rows)

    def get_latency_percentiles(self, data: pd.DataFrame) -> dict[str, float]:
        """Extract p50, p95, and p99 latency from parsed k6 data.

        Args:
            data: DataFrame returned by :meth:`parse_json_output`.

        Returns:
            Dictionary with keys ``p50``, ``p95``, ``p99`` in milliseconds.
        """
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
        """Calculate throughput (requests per second) from k6 data.

        Args:
            data: DataFrame returned by :meth:`parse_json_output`.

        Returns:
            Requests per second as a float.
        """
        http_reqs = data.loc[data["metric"] == "http_reqs"]
        if http_reqs.empty:
            return 0.0
        return float(http_reqs.iloc[0].get("rate", 0.0))

    def get_error_rate(self, data: pd.DataFrame) -> float:
        """Calculate the error rate from k6 data.

        Args:
            data: DataFrame returned by :meth:`parse_json_output`.

        Returns:
            Error rate as a fraction (0.0 – 1.0).
        """
        http_failures = data.loc[data["metric"] == "http_req_failed"]
        if http_failures.empty:
            return 0.0
        return float(http_failures.iloc[0].get("rate", 0.0))
