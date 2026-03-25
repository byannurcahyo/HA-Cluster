#!/usr/bin/env python3
"""Post-failover data consistency verification.

Connects to all 3 PostgreSQL nodes in the HA cluster and verifies:
  1. Row counts match across all nodes for every user table.
  2. MD5 checksums of key tables match across all nodes.
  3. Reports any discrepancies found.

Usage::

    python verify_consistency.py
    python verify_consistency.py --db tce_db --user tce_user --password secret
    python verify_consistency.py --tables tce_tests_logs tce_results
"""

from __future__ import annotations

import argparse
import sys
from typing import Any

import psycopg2


# -- Configuration --------------------------------------------------------

NODES: list[str] = ["node1", "node2", "node3"]
DOMAIN: str = "byannurcahyo.my.id"
PG_PORT: int = 5432

DEFAULT_DB: str = "tce_db"
DEFAULT_USER: str = "tce_user"
DEFAULT_PASSWORD: str = ""

# Tables to checksum (override with --tables)
DEFAULT_CHECKSUM_TABLES: list[str] = ["tce_tests_logs"]


# -- Helpers ---------------------------------------------------------------

def get_connection_params(
    node: str,
    dbname: str,
    user: str,
    password: str,
) -> dict[str, Any]:
    """Build psycopg2 connection parameters for a given node.

    Args:
        node:     Node short name (e.g. ``node1``).
        dbname:   Database name.
        user:     PostgreSQL user.
        password: Password.

    Returns:
        Dictionary suitable for ``psycopg2.connect(**params)``.
    """
    return {
        "host": f"{node}.{DOMAIN}",
        "port": PG_PORT,
        "dbname": dbname,
        "user": user,
        "password": password,
    }


def get_row_counts(conn_params: dict[str, Any]) -> dict[str, int]:
    """Retrieve live row counts for all public user tables.

    Args:
        conn_params: psycopg2 connection keyword arguments.

    Returns:
        Mapping of ``table_name -> n_live_tup``.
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
            return {row[0]: int(row[1]) for row in cur.fetchall()}
    finally:
        conn.close()


def get_table_checksum(
    conn_params: dict[str, Any],
    table: str,
    order_column: str = "1",
) -> str | None:
    """Compute an MD5 checksum over a full table's contents.

    Args:
        conn_params:  psycopg2 connection keyword arguments.
        table:        Table name.
        order_column: Column position or name used for deterministic ordering.

    Returns:
        MD5 hex digest string, or ``None`` on error.
    """
    query = (
        f"SELECT md5(string_agg(t::text, '')) "
        f"FROM (SELECT * FROM {table} ORDER BY {order_column}) t;"
    )
    conn = psycopg2.connect(**conn_params)
    try:
        with conn.cursor() as cur:
            cur.execute(query)
            result = cur.fetchone()
            return result[0] if result else None
    except psycopg2.Error as exc:
        print(f"    [!] Checksum error on {conn_params['host']}/{table}: {exc}")
        return None
    finally:
        conn.close()


# -- Main checks ----------------------------------------------------------

def check_row_counts(
    nodes: list[str],
    dbname: str,
    user: str,
    password: str,
) -> bool:
    """Compare row counts across all nodes and print results.

    Args:
        nodes:    List of node short names.
        dbname:   Database name.
        user:     PostgreSQL user.
        password: Password.

    Returns:
        ``True`` if all nodes are consistent.
    """
    print("\n--- Row Count Comparison ---")

    all_counts: dict[str, dict[str, int]] = {}
    for node in nodes:
        params = get_connection_params(node, dbname, user, password)
        try:
            counts = get_row_counts(params)
            all_counts[node] = counts
            print(f"  {node}: {len(counts)} tables")
        except Exception as exc:
            print(f"  {node}: FAILED ({exc})")
            all_counts[node] = {}

    # Gather all table names
    all_tables: set[str] = set()
    for counts in all_counts.values():
        all_tables.update(counts.keys())

    consistent = True
    for table in sorted(all_tables):
        values = {node: all_counts.get(node, {}).get(table, "N/A") for node in nodes}
        unique_values = set(v for v in values.values() if v != "N/A")
        status = "OK" if len(unique_values) <= 1 else "MISMATCH"
        if status == "MISMATCH":
            consistent = False
        counts_str = "  |  ".join(f"{node}={values[node]}" for node in nodes)
        print(f"  [{status}] {table}: {counts_str}")

    return consistent


def check_checksums(
    nodes: list[str],
    tables: list[str],
    dbname: str,
    user: str,
    password: str,
) -> bool:
    """Compare MD5 checksums for specified tables across nodes.

    Args:
        nodes:    List of node short names.
        tables:   Tables to checksum.
        dbname:   Database name.
        user:     PostgreSQL user.
        password: Password.

    Returns:
        ``True`` if all checksums match.
    """
    print("\n--- Checksum Comparison ---")

    # Determine order column per table
    order_columns: dict[str, str] = {
        "tce_tests_logs": "testlog_id",
    }

    consistent = True
    for table in tables:
        order_col = order_columns.get(table, "1")
        checksums: dict[str, str | None] = {}

        for node in nodes:
            params = get_connection_params(node, dbname, user, password)
            checksums[node] = get_table_checksum(params, table, order_col)

        unique = set(v for v in checksums.values() if v is not None)
        status = "OK" if len(unique) <= 1 else "MISMATCH"
        if status == "MISMATCH":
            consistent = False

        checksums_str = "  |  ".join(
            f"{node}={checksums[node] or 'ERROR'}" for node in nodes
        )
        print(f"  [{status}] {table}: {checksums_str}")

    return consistent


# -- Entry point -----------------------------------------------------------

def main() -> None:
    """Run post-failover consistency verification."""
    parser = argparse.ArgumentParser(
        description="Post-failover data consistency verification",
    )
    parser.add_argument("--db", default=DEFAULT_DB, help="Database name")
    parser.add_argument("--user", default=DEFAULT_USER, help="PostgreSQL user")
    parser.add_argument("--password", default=DEFAULT_PASSWORD, help="PostgreSQL password")
    parser.add_argument(
        "--tables",
        nargs="+",
        default=DEFAULT_CHECKSUM_TABLES,
        help="Tables to checksum",
    )
    parser.add_argument(
        "--nodes",
        nargs="+",
        default=NODES,
        help="Node short names (default: node1 node2 node3)",
    )
    args = parser.parse_args()

    print("=" * 56)
    print("  Post-Failover Data Consistency Verification")
    print("=" * 56)
    print(f"  Nodes:    {', '.join(args.nodes)}")
    print(f"  Database: {args.db}")
    print(f"  Tables:   {', '.join(args.tables)}")

    rows_ok = check_row_counts(args.nodes, args.db, args.user, args.password)
    checksums_ok = check_checksums(args.nodes, args.tables, args.db, args.user, args.password)

    print("\n" + "=" * 56)
    if rows_ok and checksums_ok:
        print("  RESULT: All nodes are CONSISTENT")
        print("=" * 56)
    else:
        print("  RESULT: INCONSISTENCIES DETECTED")
        if not rows_ok:
            print("    - Row count mismatches found")
        if not checksums_ok:
            print("    - Checksum mismatches found")
        print("=" * 56)
        sys.exit(1)


if __name__ == "__main__":
    main()
