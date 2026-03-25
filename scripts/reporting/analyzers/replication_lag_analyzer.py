"""Analyzer for PostgreSQL replication lag metrics."""

from typing import Any

import numpy as np
import pandas as pd


class ReplicationLagAnalyzer:
    """Compute statistical summaries of replication lag time series."""

    def analyze(self, lag_data: pd.DataFrame) -> dict[str, Any]:
        """Analyze replication lag data and return summary statistics.

        Args:
            lag_data: DataFrame with at least a ``value`` column containing
                      replication lag samples in seconds (as returned by
                      :meth:`PrometheusCollector.get_replication_lag`).

        Returns:
            Dictionary with keys:
                - ``median``:  median lag (seconds).
                - ``p95``:     95th-percentile lag.
                - ``p99``:     99th-percentile lag.
                - ``iqr``:     interquartile range (Q3 - Q1).
                - ``stddev``:  standard deviation.
                - ``max``:     maximum observed lag.
                - ``min``:     minimum observed lag.
                - ``mean``:    arithmetic mean.
                - ``samples``: number of data points.
        """
        if lag_data.empty or "value" not in lag_data.columns:
            return {
                "median": 0.0,
                "p95": 0.0,
                "p99": 0.0,
                "iqr": 0.0,
                "stddev": 0.0,
                "max": 0.0,
                "min": 0.0,
                "mean": 0.0,
                "samples": 0,
            }

        values: pd.Series = lag_data["value"].astype(float)

        q1 = float(np.percentile(values, 25))
        q3 = float(np.percentile(values, 75))

        return {
            "median": round(float(np.median(values)), 6),
            "p95": round(float(np.percentile(values, 95)), 6),
            "p99": round(float(np.percentile(values, 99)), 6),
            "iqr": round(q3 - q1, 6),
            "stddev": round(float(np.std(values, ddof=1)) if len(values) > 1 else 0.0, 6),
            "max": round(float(np.max(values)), 6),
            "min": round(float(np.min(values)), 6),
            "mean": round(float(np.mean(values)), 6),
            "samples": len(values),
        }
