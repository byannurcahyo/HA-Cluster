"""Collector for pre/post failover consistency snapshots."""

import json
from pathlib import Path
from typing import Any

from scripts.reporting.config import RESULTS_DIR


class ConsistencyCollector:
    """Load pre and post failover consistency JSON snapshots."""

    def find_snapshot_pair(
        self,
        topology: str,
        scenario: str = "failover",
    ) -> dict[str, Path | None]:
        """Find the latest pre/post consistency snapshot pair.

        Args:
            topology: Topology name.
            scenario: Scenario name (default: failover).

        Returns:
            Dict with 'pre' and 'post' Path or None.
        """
        base = RESULTS_DIR / scenario
        pre_files = sorted(
            base.glob(f"{topology}_pre_consistency_*.json"),
            key=lambda p: p.stat().st_mtime,
        )
        post_files = sorted(
            base.glob(f"{topology}_post_consistency_*.json"),
            key=lambda p: p.stat().st_mtime,
        )
        return {
            "pre": pre_files[-1] if pre_files else None,
            "post": post_files[-1] if post_files else None,
        }

    def load_snapshot(self, filepath: Path) -> dict[str, Any]:
        """Load a consistency snapshot JSON file.

        Args:
            filepath: Path to the JSON file.

        Returns:
            Parsed dictionary.
        """
        if not filepath or not filepath.exists():
            return {}
        with filepath.open("r", encoding="utf-8") as f:
            return json.load(f)

    def collect(
        self,
        topology: str,
        scenario: str = "failover",
    ) -> dict[str, Any]:
        """Collect and combine pre/post consistency snapshots.

        Args:
            topology: Topology name.
            scenario: Scenario name.

        Returns:
            Dict with pre_snapshot, post_snapshot, and derived RPO data.
        """
        pair = self.find_snapshot_pair(topology, scenario)
        pre_data = self.load_snapshot(pair["pre"]) if pair["pre"] else {}
        post_data = self.load_snapshot(pair["post"]) if pair["post"] else {}

        rpo = self._compute_rpo(pre_data, post_data)

        return {
            "pre_snapshot": pre_data,
            "post_snapshot": post_data,
            "rpo": rpo,
            "pre_file": str(pair["pre"]) if pair["pre"] else None,
            "post_file": str(pair["post"]) if pair["post"] else None,
        }

    @staticmethod
    def _compute_rpo(
        pre_data: dict[str, Any],
        post_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Compute RPO from pre/post row count snapshots.

        Args:
            pre_data: Pre-failover snapshot (has row_counts: {node: {table: count}}).
            post_data: Post-failover snapshot.

        Returns:
            Dict with per-table and total RPO data.
        """
        if not pre_data or not post_data:
            return {"available": False}

        pre_counts = pre_data.get("row_counts", {})
        post_counts = post_data.get("row_counts", {})

        if not pre_counts or not post_counts:
            return {"available": False}

        pre_nodes = list(pre_counts.keys())
        post_nodes = list(post_counts.keys())

        pre_ref_node = pre_nodes[0] if pre_nodes else None
        post_ref_node = post_nodes[0] if post_nodes else None

        if not pre_ref_node or not post_ref_node:
            return {"available": False}

        pre_ref = pre_counts[pre_ref_node]
        post_ref = post_counts[post_ref_node]

        all_tables = sorted(set(pre_ref.keys()) | set(post_ref.keys()))

        tables: dict[str, dict[str, int]] = {}
        total_pre = 0
        total_post = 0
        total_lost = 0
        any_pre_nonzero = False

        for table in all_tables:
            pre = pre_ref.get(table, 0)
            post = post_ref.get(table, 0)
            if pre > 0:
                any_pre_nonzero = True
            lost = max(0, pre - post)
            tables[table] = {"pre": pre, "post": post, "lost": lost}
            total_pre += pre
            total_post += post
            total_lost += lost

        if not any_pre_nonzero:
            rpo_status = "clean_baseline"
            note = "Pre-snapshot was clean (all 0). No prior data to lose."
        elif total_lost == 0:
            rpo_status = "zero_loss"
            note = "All pre-failover rows preserved after recovery."
        else:
            rpo_status = "data_loss"
            note = f"{total_lost} rows lost during failover."

        return {
            "available": True,
            "pre_ref_node": pre_ref_node,
            "post_ref_node": post_ref_node,
            "tables": tables,
            "total_pre": total_pre,
            "total_post": total_post,
            "total_lost": total_lost,
            "rpo_rows": total_lost,
            "rpo_status": rpo_status,
            "rpo_note": note,
        }
