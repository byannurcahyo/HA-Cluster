"""Analyzer for Recovery Point Objective (RPO) metrics."""

from typing import Any

import psycopg2


class RPOAnalyzer:
    """Compute RPO by comparing row counts before and after failover."""

    def analyze(self, topology: str, conn_params: dict[str, Any]) -> dict[str, Any]:
        """Analyze data loss (RPO) for a given topology.

        Connects to the database specified by ``conn_params`` and compares
        row counts in user tables before and after a failover event.

        Args:
            topology:    Topology name (e.g. ``ms-ring``).
            conn_params: Dictionary with keys:
                - ``pre_failover``: connection params dict (host, port,
                  dbname, user, password) to snapshot *before* failover.
                - ``post_failover``: connection params dict for *after*
                  failover.
                - Alternatively, ``pre_counts`` and ``post_counts`` dicts
                  mapping ``table_name -> row_count`` if already collected.

        Returns:
            Dictionary with keys:
                - ``topology``: topology name.
                - ``tables``: dict mapping table -> {pre, post, lost}.
                - ``total_pre``: total rows before failover.
                - ``total_post``: total rows after failover.
                - ``total_lost``: total rows lost.
                - ``rpo_rows``: alias for total_lost.
        """
        pre_counts = conn_params.get("pre_counts")
        post_counts = conn_params.get("post_counts")

        if pre_counts is None:
            pre_counts = self._get_row_counts(conn_params["pre_failover"])
        if post_counts is None:
            post_counts = self._get_row_counts(conn_params["post_failover"])

        tables: dict[str, dict[str, int]] = {}
        all_table_names = set(pre_counts.keys()) | set(post_counts.keys())
        total_pre = 0
        total_post = 0

        for table in sorted(all_table_names):
            pre = pre_counts.get(table, 0)
            post = post_counts.get(table, 0)
            lost = pre - post
            tables[table] = {"pre": pre, "post": post, "lost": lost}
            total_pre += pre
            total_post += post

        total_lost = total_pre - total_post

        return {
            "topology": topology,
            "tables": tables,
            "total_pre": total_pre,
            "total_post": total_post,
            "total_lost": total_lost,
            "rpo_rows": total_lost,
        }

    @staticmethod
    def _get_row_counts(conn_params: dict[str, Any]) -> dict[str, int]:
        """Connect and retrieve live row counts for all user tables.

        Args:
            conn_params: psycopg2 connection keyword arguments.

        Returns:
            Dictionary mapping ``table_name -> n_live_tup``.
        """
        query = (
            "SELECT tablename, n_live_tup "
            "FROM pg_stat_user_tables "
            "WHERE schemaname = 'public' "
            "ORDER BY tablename;"
        )

        conn = psycopg2.connect(**conn_params)
        try:
            with conn.cursor() as cur:
                cur.execute(query)
                rows = cur.fetchall()
        finally:
            conn.close()

        return {row[0]: int(row[1]) for row in rows}
