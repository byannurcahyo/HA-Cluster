"""Analyzer for throughput and error-rate metrics from k6 data."""

from typing import Any

import pandas as pd


class ThroughputAnalyzer:
    """Compute throughput and error-rate statistics from parsed k6 output."""

    def analyze(self, k6_data: pd.DataFrame) -> dict[str, Any]:
        """Analyze k6 result data and return throughput statistics.

        Args:
            k6_data: DataFrame returned by :meth:`K6Collector.parse_json_output`.

        Returns:
            Dictionary with keys:
                - ``tps``:          transactions (requests) per second.
                - ``success_rate``: fraction of successful requests (0.0 – 1.0).
                - ``error_rate``:   fraction of failed requests (0.0 – 1.0).
                - ``total_reqs``:   total number of requests (if available).
                - ``avg_duration``: average request duration in ms.
        """
        if k6_data.empty:
            return {
                "tps": 0.0,
                "success_rate": 0.0,
                "error_rate": 0.0,
                "total_reqs": 0,
                "avg_duration": 0.0,
            }

        # -- Throughput (requests/sec) ------------------------------------
        http_reqs = k6_data.loc[k6_data["metric"] == "http_reqs"]
        tps = float(http_reqs.iloc[0].get("rate", 0.0)) if not http_reqs.empty else 0.0

        # -- Total request count ------------------------------------------
        total_reqs = int(http_reqs.iloc[0].get("count", 0)) if not http_reqs.empty else 0

        # -- Error rate ---------------------------------------------------
        http_failures = k6_data.loc[k6_data["metric"] == "http_req_failed"]
        error_rate = (
            float(http_failures.iloc[0].get("rate", 0.0))
            if not http_failures.empty
            else 0.0
        )

        success_rate = 1.0 - error_rate

        # -- Average request duration -------------------------------------
        http_dur = k6_data.loc[k6_data["metric"] == "http_req_duration"]
        avg_duration = (
            float(http_dur.iloc[0].get("avg", 0.0))
            if not http_dur.empty
            else 0.0
        )

        return {
            "tps": round(tps, 2),
            "success_rate": round(success_rate, 6),
            "error_rate": round(error_rate, 6),
            "total_reqs": total_reqs,
            "avg_duration": round(avg_duration, 3),
        }
