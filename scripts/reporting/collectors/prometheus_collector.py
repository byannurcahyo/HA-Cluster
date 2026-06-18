"""Collector for Prometheus metrics via the HTTP API."""

import logging
from datetime import datetime
from typing import Any

import pandas as pd
from prometheus_api_client import PrometheusConnect

logger = logging.getLogger(__name__)

PROMETHEUS_TIMEOUT = (5, 10)


class PrometheusCollector:
    """Fetch time-series and instant metrics from a Prometheus instance."""

    def __init__(self, prometheus_url: str) -> None:
        """Initialise the collector.

        Args:
            prometheus_url: Base URL of the Prometheus server
                            (e.g. ``http://core.byannurcahyo.my.id:9090``).
        """
        self.prom = PrometheusConnect(
            url=prometheus_url,
            disable_ssl=True,
        )

    # ------------------------------------------------------------------
    # Generic helpers
    # ------------------------------------------------------------------

    def query_range(
        self,
        query: str,
        start: datetime,
        end: datetime,
        step: str = "15s",
    ) -> pd.DataFrame:
        """Execute a range query and return the result as a DataFrame.

        Args:
            query: PromQL expression.
            start: Start of the time window.
            end:   End of the time window.
            step:  Resolution step (default ``15s``).

        Returns:
            DataFrame with columns ``timestamp`` and ``value``, plus any
            label columns returned by the query.
        """
        result = self.prom.custom_query_range(
            query=query,
            start_time=start,
            end_time=end,
            step=step,
            timeout=PROMETHEUS_TIMEOUT,
        )

        rows: list[dict[str, Any]] = []
        for series in result:
            labels = {k: v for k, v in series["metric"].items()}
            for ts, val in series["values"]:
                row = {**labels, "timestamp": float(ts), "value": float(val)}
                rows.append(row)

        if not rows:
            return pd.DataFrame(columns=["timestamp", "value"])

        df = pd.DataFrame(rows)
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="s", utc=True)
        return df

    def query_instant(self, query: str) -> dict[str, Any]:
        """Execute an instant query and return the raw result dict.

        Args:
            query: PromQL expression.

        Returns:
            Dictionary with ``metric`` and ``value`` keys per series.
        """
        result = self.prom.custom_query(query=query, timeout=PROMETHEUS_TIMEOUT)
        return {"result": result}

    # ------------------------------------------------------------------
    # Domain-specific queries
    # ------------------------------------------------------------------

    def get_replication_lag(
        self,
        start: datetime,
        end: datetime,
    ) -> pd.DataFrame:
        """Return replication lag time series.

        Args:
            start: Start of the time window.
            end:   End of the time window.

        Returns:
            DataFrame with replication-lag samples.
        """
        return self.query_range(
            query="pg_replication_lag_seconds",
            start=start,
            end=end,
        )

    def get_wal_lag(
        self,
        start: datetime,
        end: datetime,
    ) -> pd.DataFrame:
        """Return WAL replication lag in bytes time series.

        This metric works for both MS (streaming) and MM (logical)
        topologies, unlike pg_replication_lag_seconds which returns 0
        for MM primaries.

        Args:
            start: Start of the time window.
            end:   End of the time window.

        Returns:
            DataFrame with WAL lag bytes per instance/application.
        """
        return self.query_range(
            query="pg_stat_replication_pg_wal_lsn_diff",
            start=start,
            end=end,
        )

    def get_replay_lag(
        self,
        start: datetime,
        end: datetime,
    ) -> pd.DataFrame:
        """Return time-based replication lag in seconds from pg_stat_replication.

        This metric exposes replay_lag, write_lag, flush_lag from the
        primary's perspective. Works for both MS and MM topologies.

        Args:
            start: Start of the time window.
            end:   End of the time window.

        Returns:
            DataFrame with lag seconds per application_name.
        """
        return self.query_range(
            query="pg_replication_time_lag_replay_lag_seconds",
            start=start,
            end=end,
        )

    def get_node_metrics(
        self,
        start: datetime,
        end: datetime,
    ) -> pd.DataFrame:
        """Return CPU, memory, and disk-IO metrics for cluster nodes.

        Args:
            start: Start of the time window.
            end:   End of the time window.

        Returns:
            Combined DataFrame with a ``metric_name`` column to distinguish
            CPU / memory / disk series.
        """
        queries: dict[str, str] = {
            "cpu_usage": (
                '100 - (avg by(instance)(rate(node_cpu_seconds_total{mode="idle"}[1m])) * 100)'
            ),
            "memory_usage": (
                "(1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes) * 100"
            ),
            "disk_io_read": 'rate(node_disk_read_bytes_total{device="sda"}[1m])',
            "disk_io_write": 'rate(node_disk_written_bytes_total{device="sda"}[1m])',
        }

        frames: list[pd.DataFrame] = []
        for name, query in queries.items():
            df = self.query_range(query=query, start=start, end=end)
            df["metric_name"] = name
            frames.append(df)

        if not frames:
            return pd.DataFrame()
        return pd.concat(frames, ignore_index=True)

    def get_patroni_metrics(
        self,
        start: datetime,
        end: datetime,
    ) -> pd.DataFrame:
        """Return Patroni-related metrics (leader changes, state).

        Args:
            start: Start of the time window.
            end:   End of the time window.

        Returns:
            Combined DataFrame with Patroni metrics.
        """
        queries: dict[str, str] = {
            "patroni_leader_changes": "changes(patroni_master[1m])",
            "patroni_running": "patroni_running",
        }

        frames: list[pd.DataFrame] = []
        for name, query in queries.items():
            df = self.query_range(query=query, start=start, end=end)
            df["metric_name"] = name
            frames.append(df)

        if not frames:
            return pd.DataFrame()
        return pd.concat(frames, ignore_index=True)
