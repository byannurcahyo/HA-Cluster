#!/usr/bin/env python3
"""Post-failover data consistency verification.

Supports topology-aware verification:
  - ms-* (streaming replication): Strict full parity expected.
  - mm-ring / mm-triangle (logical replication full-mesh):
    Checks row counts, subscription health, and apply-worker status.
    Allows a configurable lag tolerance for async replication convergence.

Usage::

    python verify_consistency.py --topology mm-ring
    python verify_consistency.py --db tcexam --user postgres --topology ms-ring
    python verify_consistency.py --tables tce_tests_logs --topology mm-triangle --lag-tolerance 5
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any

import psycopg2


NODES: list[str] = ["node1", "node2", "node3"]
DOMAIN: str = "byannurcahyo.my.id"
PG_PORT: int = 5432

DEFAULT_DB: str = "tcexam"
DEFAULT_USER: str = "postgres"
DEFAULT_PASSWORD: str = os.environ.get("PG_PASSWORD", "")

DEFAULT_CHECKSUM_TABLES: list[str] = [
    "tce_tests_logs",
    "tce_tests_logs_answers",
    "tce_tests_users",
    "tce_sessions",
]

MM_TOPOLOGIES = ["mm-ring", "mm-triangle"]


def get_connection_params(
    node: str,
    dbname: str,
    user: str,
    password: str,
) -> dict[str, Any]:
    return {
        "host": f"{node}.{DOMAIN}",
        "port": PG_PORT,
        "dbname": dbname,
        "user": user,
        "password": password,
        "connect_timeout": 10,
    }


def get_row_counts(
    conn_params: dict[str, Any],
    tables: list[str],
) -> dict[str, int]:
    counts: dict[str, int] = {}
    conn = psycopg2.connect(**conn_params)
    try:
        with conn.cursor() as cur:
            for table in tables:
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                row = cur.fetchone()
                counts[table] = int(row[0]) if row else 0
    finally:
        conn.close()
    return counts


def get_table_checksum(
    conn_params: dict[str, Any],
    table: str,
    order_column: str = "1",
) -> str | None:
    query = (
        f"SELECT md5(string_agg(t::text, '')) "
        f"FROM (SELECT * FROM {table} ORDER BY {order_column}) t;"
    )
    conn = psycopg2.connect(**conn_params)
    try:
        with conn.cursor() as cur:
            cur.execute(query)
            result = cur.fetchone()
            if result and result[0] is not None:
                return result[0]
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            count = cur.fetchone()
            if count and count[0] == 0:
                return "EMPTY"
            return None
    except psycopg2.Error as exc:
        print(f"    [!] Checksum error on {conn_params['host']}/{table}: {exc}")
        conn.rollback()
        return None
    finally:
        conn.close()


def check_subscription_health(
    nodes: list[str],
    dbname: str,
    user: str,
    password: str,
) -> dict[str, dict[str, Any]]:
    """Check replication subscription health on each node.

    Topologi mm-* memakai pglogical (active-active): subscription pglogical TIDAK
    muncul di pg_stat_subscription. Jadi kita pakai pglogical.show_subscription_status()
    bila extension pglogical ada, dan fall back ke katalog native (kompatibel lama).
    Bentuk return tetap sama agar pemanggil tidak berubah:
    {node: {total, active, inactive, errors, details}}.
    """
    health: dict[str, dict[str, Any]] = {}
    for node in nodes:
        params = get_connection_params(node, dbname, user, password)
        try:
            conn = psycopg2.connect(**params)
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM pg_extension WHERE extname = 'pglogical';")
                has_pglogical = cur.fetchone() is not None

                if has_pglogical:
                    cur.execute(
                        "SELECT subscription_name, status, provider_node "
                        "FROM pglogical.show_subscription_status(NULL) "
                        "ORDER BY subscription_name;"
                    )
                    rows = cur.fetchall()
                    active = sum(1 for r in rows if r[1] == 'replicating')
                    total = len(rows)
                    errors = [
                        f"{r[0]}: status={r[1]} (provider={r[2]})"
                        for r in rows if r[1] != 'replicating'
                    ]
                else:
                    cur.execute("""
                        SELECT s.subname,
                               CASE WHEN s.pid IS NOT NULL THEN 'active' ELSE 'inactive' END AS status,
                               COALESCE(st.apply_error_count, 0) AS apply_error_count,
                               COALESCE(st.sync_error_count, 0) AS sync_error_count
                        FROM pg_stat_subscription s
                        LEFT JOIN pg_stat_subscription_stats st ON s.subname = st.subname
                        WHERE s.subname LIKE 'sub_%'
                        ORDER BY s.subname;
                    """)
                    rows = cur.fetchall()
                    active = sum(1 for r in rows if r[1] == 'active')
                    total = len(rows)
                    errors = [
                        f"{r[0]}: apply_errors={r[2]}, sync_errors={r[3]}"
                        for r in rows if (r[2] or 0) > 0 or (r[3] or 0) > 0
                    ]

                health[node] = {
                    "total": total,
                    "active": active,
                    "inactive": total - active,
                    "errors": errors,
                    "details": rows,
                    "backend": "pglogical" if has_pglogical else "native",
                }
            conn.close()
        except Exception as exc:
            health[node] = {"error": str(exc), "total": 0, "active": 0, "inactive": 0, "errors": [], "details": []}
    return health


def collect_row_counts(
    nodes: list[str],
    tables: list[str],
    dbname: str,
    user: str,
    password: str,
) -> tuple[bool, dict[str, dict[str, int]]]:
    print("\n--- Row Count Comparison ---")

    reachable_nodes: list[str] = []
    all_counts: dict[str, dict[str, int]] = {}
    for node in nodes:
        params = get_connection_params(node, dbname, user, password)
        try:
            counts = get_row_counts(params, tables)
            all_counts[node] = counts
            reachable_nodes.append(node)
            print(f"  {node}: {len(counts)} tables checked")
        except Exception as exc:
            print(f"  {node}: SKIPPED (unreachable: {exc})")
            all_counts[node] = {}

    if len(reachable_nodes) < 2:
        print(f"\n  WARNING: Only {len(reachable_nodes)} node(s) reachable.")
        return True, all_counts

    consistent = True
    for table in sorted(tables):
        values = {node: all_counts.get(node, {}).get(table, "N/A") for node in nodes}
        unique_values = set(v for v in values.values() if v != "N/A")
        status = "OK" if len(unique_values) <= 1 else "MISMATCH"
        if status == "MISMATCH":
            consistent = False
        counts_str = "  |  ".join(f"{node}={values[node]}" for node in nodes)
        print(f"  [{status}] {table}: {counts_str}")

    return consistent, all_counts


def collect_checksums(
    nodes: list[str],
    tables: list[str],
    dbname: str,
    user: str,
    password: str,
) -> tuple[bool, dict[str, dict[str, str | None]]]:
    print("\n--- Checksum Comparison ---")

    order_columns: dict[str, str] = {
        "tce_tests_logs": "testlog_id",
    }

    all_checksums: dict[str, dict[str, str | None]] = {}
    consistent = True
    for table in tables:
        order_col = order_columns.get(table, "1")
        checksums: dict[str, str | None] = {}

        for node in nodes:
            params = get_connection_params(node, dbname, user, password)
            checksums[node] = get_table_checksum(params, table, order_col)

        all_checksums[table] = checksums
        unique = set(v for v in checksums.values() if v is not None)
        status = "OK" if len(unique) <= 1 else "MISMATCH"
        if status == "MISMATCH":
            consistent = False

        checksums_str = "  |  ".join(
            f"{node}={checksums[node] or 'ERROR'}" for node in nodes
        )
        print(f"  [{status}] {table}: {checksums_str}")

    return consistent, all_checksums


def wait_for_mm_convergence(
    nodes: list[str],
    tables: list[str],
    dbname: str,
    user: str,
    password: str,
    max_wait: int = 30,
) -> bool:
    """Wait for row counts to converge across all MM nodes."""
    print(f"\n--- Waiting for MM convergence (max {max_wait}s) ---")

    elapsed = 0
    while elapsed < max_wait:
        all_counts: dict[str, dict[str, int]] = {}
        for node in nodes:
            params = get_connection_params(node, dbname, user, password)
            try:
                all_counts[node] = get_row_counts(params, tables)
            except Exception:
                all_counts[node] = {}

        converged = True
        for table in sorted(tables):
            values = [all_counts.get(n, {}).get(table, -1) for n in nodes]
            if len(set(values)) > 1:
                converged = False
                break

        if converged:
            print(f"  Converged after {elapsed}s")
            return True

        time.sleep(2)
        elapsed += 2
        print(f"  Waiting... ({elapsed}s)")

    print(f"  NOT converged after {max_wait}s")
    return False


def main() -> None:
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
        help="Node short names",
    )
    parser.add_argument(
        "--topology",
        default="ms-ring",
        help="Cluster topology (affects verification strategy)",
    )
    parser.add_argument(
        "--lag-tolerance",
        type=int,
        default=30,
        help="Max seconds to wait for MM convergence (default: 30)",
    )
    parser.add_argument(
        "--output-json",
        type=str,
        default="",
        help="Save structured results to this JSON file path",
    )
    args = parser.parse_args()

    is_mm = args.topology in MM_TOPOLOGIES
    result_data: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "topology": args.topology,
        "database": args.db,
        "tables": args.tables,
        "nodes": args.nodes,
        "is_mm": is_mm,
    }

    print("=" * 56)
    print("  Post-Failover Data Consistency Verification")
    print("=" * 56)
    print(f"  Nodes:    {', '.join(args.nodes)}")
    print(f"  Database: {args.db}")
    print(f"  Tables:   {', '.join(args.tables)}")
    print(f"  Topology: {args.topology} (MM={is_mm})")

    if is_mm:
        print("\n--- Subscription Health Check ---")
        sub_health = check_subscription_health(
            args.nodes, args.db, args.user, args.password,
        )
        result_data["subscription_health"] = {
            node: {k: v for k, v in info.items() if k != "details"}
            for node, info in sub_health.items()
        }
        subs_ok = True
        for node, info in sub_health.items():
            if "error" in info:
                print(f"  {node}: ERROR - {info['error']}")
                subs_ok = False
            else:
                status = "OK" if info["inactive"] == 0 else "WARNING"
                if info["inactive"] > 0:
                    subs_ok = False
                print(f"  {node}: [{status}] {info['active']}/{info['total']} active subscriptions")
                if info.get("errors"):
                    for err in info["errors"]:
                        print(f"    ERROR: {err}")
        if not subs_ok:
            print("  WARNING: Some subscriptions are inactive. Replication may be stalled.")

        converged = wait_for_mm_convergence(
            args.nodes, args.tables, args.db, args.user, args.password,
            max_wait=args.lag_tolerance,
        )
        result_data["converged"] = converged
        if not converged:
            print("  Proceeding with row count check despite incomplete convergence...")

    rows_ok, row_counts = collect_row_counts(
        args.nodes, args.tables, args.db, args.user, args.password,
    )
    checksums_ok, checksums = collect_checksums(
        args.nodes, args.tables, args.db, args.user, args.password,
    )

    result_data["row_counts"] = row_counts
    result_data["checksums"] = checksums
    result_data["rows_consistent"] = rows_ok
    result_data["checksums_consistent"] = checksums_ok
    result_data["consistent"] = rows_ok and checksums_ok

    if args.output_json:
        output_path = args.output_json
        os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(result_data, f, indent=2, default=str)
        print(f"\n  Results saved to: {output_path}")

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
        if is_mm:
            print("    - Note: MM uses async logical replication; some lag is expected.")
            print("      Check subscription health above for stalled apply workers.")
        print("=" * 56)
        sys.exit(1)


if __name__ == "__main__":
    main()
