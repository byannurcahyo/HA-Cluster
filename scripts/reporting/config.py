"""Configuration for the HA-Cluster reporting and analysis module."""

from pathlib import Path

# Prometheus endpoint
PROMETHEUS_URL: str = "http://monitoring.byannurcahyo.my.id:9090"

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
