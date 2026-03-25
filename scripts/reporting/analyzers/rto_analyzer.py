"""Analyzer for Recovery Time Objective (RTO) metrics."""

from typing import Any


class RTOAnalyzer:
    """Compute RTO statistics per topology from failover log data."""

    def analyze(self, topology: str, failover_data: dict[str, Any]) -> dict[str, Any]:
        """Analyze failover data and return RTO statistics for a topology.

        Args:
            topology:      Topology name (e.g. ``ms-ring``, ``mm-triangle``).
            failover_data: Dictionary returned by
                           :meth:`FailoverLogCollector.parse_failover_log`,
                           or a dictionary with key ``runs`` containing a list
                           of such dicts for multiple failover runs.

        Returns:
            Dictionary with keys:
                - ``topology``: topology name.
                - ``rto_seconds``: single RTO or mean RTO across runs.
                - ``rto_min``: minimum RTO across runs.
                - ``rto_max``: maximum RTO across runs.
                - ``inject_node``: node where failure was injected.
                - ``recovery_node``: node that assumed primary role.
                - ``runs``: number of failover runs analyzed.
        """
        # Support both single-run and multi-run input
        if "runs" in failover_data:
            runs: list[dict[str, Any]] = failover_data["runs"]
        else:
            runs = [failover_data]

        rto_values: list[float] = []
        inject_nodes: list[str] = []
        recovery_nodes: list[str] = []

        for run in runs:
            rto = run.get("rto_seconds")
            if rto is not None:
                rto_values.append(float(rto))
            inject_node = run.get("inject_node")
            if inject_node:
                inject_nodes.append(inject_node)
            recovery_node = run.get("recovery_node")
            if recovery_node:
                recovery_nodes.append(recovery_node)

        if not rto_values:
            return {
                "topology": topology,
                "rto_seconds": None,
                "rto_min": None,
                "rto_max": None,
                "inject_node": None,
                "recovery_node": None,
                "runs": 0,
            }

        mean_rto = sum(rto_values) / len(rto_values)

        return {
            "topology": topology,
            "rto_seconds": round(mean_rto, 3),
            "rto_min": round(min(rto_values), 3),
            "rto_max": round(max(rto_values), 3),
            "inject_node": inject_nodes[0] if inject_nodes else None,
            "recovery_node": recovery_nodes[-1] if recovery_nodes else None,
            "runs": len(rto_values),
        }
