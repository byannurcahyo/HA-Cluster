"""Configuration for the HA-Cluster reporting and analysis module."""

import os
from pathlib import Path

# Prometheus endpoint (behind Nginx reverse proxy)
PROMETHEUS_URL: str = "http://monitoring.byannurcahyo.my.id/prometheus"

# Topology names used across the benchmarking suite
TOPOLOGY_NAMES: list[str] = [
    "ms-ring",
    "ms-triangle",
    "mm-ring",
    "mm-triangle",
]

# Project root resolved relative to this file
_PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]

# Directory containing raw k6 / failover results
RESULTS_DIR: Path = _PROJECT_ROOT / "docs" / "results"

# Directory for generated charts, CSVs, and reports
OUTPUT_DIR: Path = _PROJECT_ROOT / "docs" / "results" / "reports"

# Cluster node configuration
NODES: list[str] = ["node1", "node2", "node3"]
DOMAIN: str = "byannurcahyo.my.id"
PATRONI_PORT: int = 8008
PG_PORT: int = 5432

# Database connection defaults
PG_USER: str = "postgres"
PG_DB: str = "tcexam"
PG_PASSWORD: str = os.environ.get("PG_PASSWORD", "")

# Tables for consistency verification (all test-related TCExam tables)
CONSISTENCY_TABLES: list[str] = [
    "tce_tests_logs",
    "tce_tests_logs_answers",
    "tce_tests_users",
    "tce_sessions",
]

# VU levels for multi-level testing
VU_LEVELS: list[int] = [100, 250, 500, 750, 1000]
