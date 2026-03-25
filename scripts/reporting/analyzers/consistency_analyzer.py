"""Analyzer for cross-node data consistency checks."""

import hashlib
from typing import Any

import psycopg2


class ConsistencyAnalyzer:
    """Verify data consistency across multiple PostgreSQL nodes."""

    def check_row_counts(self, connections: list[dict[str, Any]]) -> dict[str, Any]:
        """Compare row counts for all user tables across nodes.

        Args:
            connections: List of psycopg2 connection-parameter dicts, one per
                         node.  Each dict should contain ``host``, ``port``,
                         ``dbname``, ``user``, ``password``.

        Returns:
            Dictionary with keys:
                - ``consistent``: ``True`` if all nodes agree on every table.
                - ``nodes``: dict mapping ``host -> {table -> row_count}``.
                - ``discrepancies``: list of tables where counts differ.
        """
        query = (
            "SELECT tablename, n_live_tup "
            "FROM pg_stat_user_tables "
            "WHERE schemaname = 'public' "
            "ORDER BY tablename;"
        )

        nodes: dict[str, dict[str, int]] = {}

        for params in connections:
            host = params.get("host", "unknown")
            conn = psycopg2.connect(**params)
            try:
                with conn.cursor() as cur:
                    cur.execute(query)
                    rows = cur.fetchall()
            finally:
                conn.close()

            nodes[host] = {row[0]: int(row[1]) for row in rows}

        # -- Detect discrepancies ----------------------------------------
        all_tables: set[str] = set()
        for counts in nodes.values():
            all_tables.update(counts.keys())

        discrepancies: list[dict[str, Any]] = []
        for table in sorted(all_tables):
            values = {host: counts.get(table, 0) for host, counts in nodes.items()}
            unique = set(values.values())
            if len(unique) > 1:
                discrepancies.append({"table": table, "counts": values})

        return {
            "consistent": len(discrepancies) == 0,
            "nodes": nodes,
            "discrepancies": discrepancies,
        }

    def check_checksums(
        self,
        connections: list[dict[str, Any]],
        tables: list[str],
    ) -> dict[str, Any]:
        """Compare MD5 checksums of table contents across nodes.

        For each table, the checksum is computed by ordering rows by primary
        key and aggregating the text representation into an MD5 hash.

        Args:
            connections: List of psycopg2 connection-parameter dicts.
            tables:      List of table names to checksum.

        Returns:
            Dictionary with keys:
                - ``consistent``: ``True`` if all checksums match.
                - ``checksums``: dict mapping ``table -> {host -> md5}``.
                - ``discrepancies``: list of tables where checksums differ.
        """
        checksums: dict[str, dict[str, str]] = {t: {} for t in tables}

        for params in connections:
            host = params.get("host", "unknown")
            conn = psycopg2.connect(**params)
            try:
                with conn.cursor() as cur:
                    for table in tables:
                        query = (
                            f"SELECT md5(string_agg(t::text, '')) "
                            f"FROM (SELECT * FROM {table} ORDER BY 1) t;"
                        )
                        try:
                            cur.execute(query)
                            result = cur.fetchone()
                            checksums[table][host] = result[0] if result and result[0] else "NULL"
                        except psycopg2.Error:
                            checksums[table][host] = "ERROR"
                            conn.rollback()
            finally:
                conn.close()

        discrepancies: list[dict[str, Any]] = []
        for table in tables:
            unique = set(checksums[table].values())
            if len(unique) > 1:
                discrepancies.append({"table": table, "checksums": checksums[table]})

        return {
            "consistent": len(discrepancies) == 0,
            "checksums": checksums,
            "discrepancies": discrepancies,
        }
