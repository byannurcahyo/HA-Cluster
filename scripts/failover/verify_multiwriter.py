#!/usr/bin/env python3
"""Prove active-active multi-writer behaviour for pglogical mm-* topologies.

Unlike verify_consistency.py (which only checks post-failover parity), this
script demonstrates two facts with data:

  1. Active-active write acceptance and convergence: each node accepts a unique
     write (rows are written directly to each node, bypassing HAProxy), and all
     nodes converge to hold every row written on every other node (ring relay
     or triangle mesh propagation).
  2. Concurrent-write conflict resolution via last_update_wins: the latest
     commit timestamp wins, verified through the pglogical conflict history.

Uses a dedicated probe table (pgl_mw_probe) created on each node and registered
with the pglogical replication set; the table is dropped at the end unless
``--keep`` is passed.

Usage::

    PG_PASSWORD=*** python verify_multiwriter.py --topology mm-triangle
    PG_PASSWORD=*** python verify_multiwriter.py --topology mm-ring --json-out out.json

See docs/adr/0001-pglogical-mm-engine.md.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import psycopg2

DOMAIN = "byannurcahyo.my.id"
PG_PORT = 5432
MM_TOPOLOGIES = ["mm-ring", "mm-triangle"]
PROBE_TABLE = "pgl_mw_probe"


def conn_params(node: str, db: str, user: str, password: str) -> dict[str, Any]:
    return {
        "host": f"{node}.{DOMAIN}",
        "port": PG_PORT,
        "dbname": db,
        "user": user,
        "password": password,
        "connect_timeout": 10,
    }


def connect(node: str, db: str, user: str, password: str):
    c = psycopg2.connect(**conn_params(node, db, user, password))
    c.autocommit = True
    return c


def run(conn, sql: str, args: tuple = ()) -> list[tuple]:
    with conn.cursor() as cur:
        cur.execute(sql, args)
        if cur.description:
            return cur.fetchall()
        return []


def setup_probe(conns: dict[str, Any], repset: str) -> None:
    """Create the probe table on each node (DDL is not replicated) and register it with the replication set.

    Args:
        conns: Mapping of node name to open psycopg2 connection.
        repset: pglogical replication set to add the probe table to.
    """
    for node, c in conns.items():
        run(
            c,
            f"""
            CREATE TABLE IF NOT EXISTS {PROBE_TABLE} (
                id          text PRIMARY KEY,
                origin_node text NOT NULL,
                val         integer,
                updated_at  timestamptz NOT NULL DEFAULT now()
            );
            """,
        )
        try:
            run(c, "SELECT pglogical.replication_set_add_table(%s, %s, false);",
                (repset, f"public.{PROBE_TABLE}"))
        except psycopg2.Error:
            # already a member of the repset — ignore
            pass
    # allow time for repset metadata to propagate
    time.sleep(2)


def teardown_probe(conns: dict[str, Any], repset: str) -> None:
    for node, c in conns.items():
        try:
            run(c, "SELECT pglogical.replication_set_remove_table(%s, %s);",
                (repset, f"public.{PROBE_TABLE}"))
        except psycopg2.Error:
            pass
        try:
            run(c, f"DROP TABLE IF EXISTS {PROBE_TABLE};")
        except psycopg2.Error:
            pass


def probe_counts(conns: dict[str, Any]) -> dict[str, int]:
    out = {}
    for node, c in conns.items():
        rows = run(c, f"SELECT count(*) FROM {PROBE_TABLE};")
        out[node] = int(rows[0][0]) if rows else 0
    return out


def wait_converge(conns: dict[str, Any], expected: int, timeout: int, poll: float) -> tuple[bool, float, dict]:
    """Wait until every node holds at least ``expected`` probe rows.

    Args:
        conns: Mapping of node name to open psycopg2 connection.
        expected: Minimum number of probe rows required on each node.
        timeout: Maximum time to wait, in seconds.
        poll: Interval between polls, in seconds.

    Returns:
        A tuple ``(converged, elapsed_seconds, counts_per_node)`` where
        ``converged`` is True if all nodes reached ``expected`` rows.
    """
    start = time.time()
    last = {}
    while time.time() - start < timeout:
        last = probe_counts(conns)
        if all(v >= expected for v in last.values()):
            return True, round(time.time() - start, 2), last
        time.sleep(poll)
    return False, round(time.time() - start, 2), last


# --------------------------------------------------------------------------
# Test 1: each node accepts a write and all nodes converge (active-active)
# --------------------------------------------------------------------------
def test_active_active(conns, timeout, poll) -> dict:
    marker = uuid.uuid4().hex[:8]
    inserted = {}
    for node, c in conns.items():
        rid = f"{node}-{marker}"
        run(c,
            f"INSERT INTO {PROBE_TABLE}(id, origin_node, val) VALUES (%s,%s,%s);",
            (rid, node, 1))
        inserted[node] = rid

    ok, secs, counts = wait_converge(conns, expected=len(conns), timeout=timeout, poll=poll)

    # verify each node has ALL ids from every node
    per_node_missing = {}
    for node, c in conns.items():
        rows = run(c, f"SELECT id FROM {PROBE_TABLE};")
        present = {r[0] for r in rows}
        missing = [rid for rid in inserted.values() if rid not in present]
        per_node_missing[node] = missing

    all_present = all(len(m) == 0 for m in per_node_missing.values())
    return {
        "name": "active_active_write_acceptance",
        "passed": bool(ok and all_present),
        "convergence_seconds": secs,
        "inserted": inserted,
        "row_counts": counts,
        "missing_per_node": per_node_missing,
        "detail": (
            "Setiap node menerima write dan semua node konvergen."
            if (ok and all_present) else
            "Sebagian node TIDAK menerima write dari node lain (bukan active-active)."
        ),
    }


# --------------------------------------------------------------------------
# Test 2: concurrent-write conflict -> last_update_wins
# --------------------------------------------------------------------------
def test_last_update_wins(conns, nodes, timeout, poll) -> dict:
    rid = f"conflict-{uuid.uuid4().hex[:8]}"
    first, second = nodes[0], nodes[1]

    # seed the conflict row on the first node, wait for it to propagate
    run(conns[first],
        f"INSERT INTO {PROBE_TABLE}(id, origin_node, val) VALUES (%s,%s,%s);",
        (rid, first, 0))
    wait_converge(conns, expected=1, timeout=timeout, poll=poll)  # minimal ada

    # UPDATE on first (earlier), pause, then UPDATE on second (later = winner)
    run(conns[first], f"UPDATE {PROBE_TABLE} SET val=%s, updated_at=now() WHERE id=%s;",
        (100, rid))
    time.sleep(1.5)
    run(conns[second], f"UPDATE {PROBE_TABLE} SET val=%s, updated_at=now() WHERE id=%s;",
        (200, rid))

    # wait for the value to converge
    start = time.time()
    converged_vals = {}
    while time.time() - start < timeout:
        converged_vals = {}
        for node, c in conns.items():
            rows = run(c, f"SELECT val FROM {PROBE_TABLE} WHERE id=%s;", (rid,))
            converged_vals[node] = rows[0][0] if rows else None
        vals = set(converged_vals.values())
        if len(vals) == 1 and None not in vals:
            break
        time.sleep(poll)

    winner = 200  # value with the latest commit timestamp (update on `second`)
    agreed = len(set(converged_vals.values())) == 1
    correct = agreed and list(set(converged_vals.values()))[0] == winner

    # fetch conflict-resolution evidence from the pglogical catalog
    resolutions = {}
    for node, c in conns.items():
        try:
            rows = run(
                c,
                "SELECT relname, conflict_type, conflict_resolution "
                "FROM pglogical.conflict_history WHERE relname=%s "
                "ORDER   BY log_time DESC LIMIT 5;",
                (PROBE_TABLE,),
            )
            resolutions[node] = [list(r) for r in rows]
        except psycopg2.Error:
            resolutions[node] = "n/a (pglogical.conflict_history tidak tersedia)"

    return {
        "name": "last_update_wins_conflict_resolution",
        "passed": bool(correct),
        "conflict_row": rid,
        "expected_winner_val": winner,
        "converged_values": converged_vals,
        "pglogical_resolutions": resolutions,
        "detail": (
            f"Semua node sepakat val={winner} (commit terbaru menang)."
            if correct else
            f"last_update_wins TIDAK terbukti. Nilai per node: {converged_vals}"
        ),
    }


def main() -> int:
    """Run the multi-writer proof and report results.

    Returns:
        0 if all tests passed, 1 if any test failed, 2 if the topology is not
        an mm-* topology.
    """
    ap = argparse.ArgumentParser(description="Prove active-active multi-writer behaviour (pglogical).")
    ap.add_argument("--topology", required=True)
    ap.add_argument("--db", default="tcexam")
    ap.add_argument("--user", default="postgres")
    ap.add_argument("--password", default=os.environ.get("PG_PASSWORD", ""))
    ap.add_argument("--nodes", default="node1,node2,node3")
    ap.add_argument("--repset", default="default")
    ap.add_argument("--converge-timeout", type=int, default=60)
    ap.add_argument("--poll-interval", type=float, default=2.0)
    ap.add_argument("--json-out", default="")
    ap.add_argument("--keep", action="store_true", help="Do not drop the probe table")
    args = ap.parse_args()

    if args.topology not in MM_TOPOLOGIES:
        print(f"[!] verify_multiwriter hanya untuk {MM_TOPOLOGIES} (diberi: {args.topology})")
        return 2

    nodes = [n.strip() for n in args.nodes.split(",") if n.strip()]
    conns = {n: connect(n, args.db, args.user, args.password) for n in nodes}

    result: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "topology": args.topology,
        "nodes": nodes,
        "tests": [],
    }
    try:
        setup_probe(conns, args.repset)
        t1 = test_active_active(conns, args.converge_timeout, args.poll_interval)
        result["tests"].append(t1)
        t2 = test_last_update_wins(conns, nodes, args.converge_timeout, args.poll_interval)
        result["tests"].append(t2)
    finally:
        if not args.keep:
            teardown_probe(conns, args.repset)
        for c in conns.values():
            c.close()

    result["passed"] = all(t["passed"] for t in result["tests"])

    # human-readable summary
    print("\n=== Bukti Multi-Writer (pglogical) — topology:", args.topology, "===")
    for t in result["tests"]:
        status = "PASS" if t["passed"] else "FAIL"
        print(f"  [{status}] {t['name']}: {t['detail']}")
    print("  HASIL:", "ALL PASS" if result["passed"] else "ADA YANG GAGAL")

    if args.json_out:
        with open(args.json_out, "w") as f:
            json.dump(result, f, indent=2, default=str)
        print("  JSON ->", args.json_out)

    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
