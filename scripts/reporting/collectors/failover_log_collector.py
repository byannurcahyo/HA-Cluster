"""Collector for failover timing logs produced by auto_inject.sh."""

import re
from pathlib import Path
from typing import Any


class FailoverLogCollector:
    """Parse failover log files and compute RTO values."""

    def find_latest_file(self, results_dir: str, topology: str, scenario: str = "failover") -> Path | None:
        """Find the most recent failover log for a topology.

        Args:
            results_dir: Base results directory.
            topology: Topology name.
            scenario: Scenario name (default: failover).

        Returns:
            Path to the failover log file, or None.
        """
        search_dirs = [scenario, "failover"]
        if scenario not in ("failover",):
            search_dirs.insert(0, scenario)

        for subdir in search_dirs:
            base = Path(results_dir) / subdir

            timestamped = sorted(
                base.glob(f"{topology}_failover_*.log"),
                key=lambda p: p.stat().st_mtime,
            )
            if timestamped:
                return timestamped[-1]

            candidate = base / f"{topology}_failover.log"
            if candidate.exists():
                return candidate
        return None

    def parse_failover_log(self, filepath: str) -> dict[str, Any]:
        """Parse a failover log file and extract timestamped events.

        Expected log lines::

            FAILURE_INJECTED: <epoch> NODE: <name>
            RECOVERY_DETECTED: <epoch> NODE: <name> RTO: <seconds>s

        Args:
            filepath: Path to the failover log file.

        Returns:
            Dictionary with keys:
                - ``inject_time``: epoch seconds when failure was injected.
                - ``inject_node``: name of the node where failure was injected.
                - ``recovery_time``: epoch seconds when recovery was detected.
                - ``recovery_node``: name of the node that assumed primary.
                - ``rto_seconds``: computed RTO in seconds.
                - ``raw_lines``: list of all non-empty lines.
        """
        path = Path(filepath)
        lines = path.read_text(encoding="utf-8").strip().splitlines()

        result: dict[str, Any] = {
            "inject_time": None,
            "inject_node": None,
            "recovery_time": None,
            "recovery_node": None,
            "rto_seconds": None,
            "raw_lines": [l.strip() for l in lines if l.strip()],
        }

        inject_pattern = re.compile(
            r"FAILURE_INJECTED:\s*(\d+)\s+NODE:\s*(\S+)"
        )
        recovery_pattern = re.compile(
            r"RECOVERY_DETECTED:\s*(\d+)\s+NODE:\s*(\S+)\s+RTO:\s*(\d+)s"
        )

        for line in lines:
            m_inject = inject_pattern.search(line)
            if m_inject:
                result["inject_time"] = float(m_inject.group(1))
                result["inject_node"] = m_inject.group(2)

            m_recovery = recovery_pattern.search(line)
            if m_recovery:
                result["recovery_time"] = float(m_recovery.group(1))
                result["recovery_node"] = m_recovery.group(2)
                result["rto_seconds"] = float(m_recovery.group(3))

        # Compute RTO from timestamps if not already present
        if (
            result["rto_seconds"] is None
            and result["inject_time"] is not None
            and result["recovery_time"] is not None
        ):
            result["rto_seconds"] = self.calculate_rto(
                inject_time=result["inject_time"],
                recovery_time=result["recovery_time"],
            )

        return result

    @staticmethod
    def calculate_rto(inject_time: float, recovery_time: float) -> float:
        """Calculate Recovery Time Objective from two epoch timestamps.

        Args:
            inject_time:   Epoch seconds when the failure was injected.
            recovery_time: Epoch seconds when the cluster recovered.

        Returns:
            RTO in seconds.
        """
        return recovery_time - inject_time
