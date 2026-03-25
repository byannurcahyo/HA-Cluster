#!/usr/bin/env python3
"""Run TCExam SQL migration files against the database.

Usage:
    python migrate.py --sql-dir /path/to/tcexam/install/
"""

import argparse
import os
import sys
from pathlib import Path
from typing import Optional

import psycopg2

from config import get_connection


def run_sql_file(
    conn: psycopg2.extensions.connection,
    filepath: Path,
) -> bool:
    """Execute a SQL file against the database.

    Statements are executed inside a single transaction.  If any
    statement fails the transaction is rolled back and the error is
    printed, but the process continues so that "already exists" errors
    do not halt the migration.

    Args:
        conn: An open psycopg2 connection.
        filepath: Path to the ``.sql`` file.

    Returns:
        ``True`` if the file executed without errors, ``False`` otherwise.
    """
    print(f"  [*] Executing {filepath.name} ...")
    sql: str = filepath.read_text(encoding="utf-8")

    try:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()
        print(f"  [+] {filepath.name} executed successfully")
        return True
    except psycopg2.Error as exc:
        conn.rollback()
        print(f"  [!] Error in {filepath.name}: {exc}")
        print("      (rolled back — tables may already exist)")
        return False


def main() -> None:
    """Parse arguments and run migration SQL files."""
    parser = argparse.ArgumentParser(
        description="Run TCExam SQL migrations against PostgreSQL",
    )
    parser.add_argument(
        "--sql-dir",
        required=True,
        help="Path to TCExam install/ directory containing SQL files",
    )
    parser.add_argument("--host", default=None, help="Database host")
    parser.add_argument("--port", type=int, default=None, help="Database port")
    parser.add_argument("--dbname", default=None, help="Database name")
    parser.add_argument("--user", default=None, help="Database user")
    parser.add_argument("--password", default=None, help="Database password")

    args = parser.parse_args()

    sql_dir = Path(args.sql_dir)
    if not sql_dir.is_dir():
        print(f"Error: {sql_dir} is not a directory")
        sys.exit(1)

    # Ordered migration file candidates to execute.
    # Keep compatibility with older file naming (`pgsql_...`) and
    # current upstream naming (`postgresql_...`).
    migration_files: list[list[str]] = [
        ["postgresql_db_structure.sql", "pgsql_db_structure.sql"],
        ["db_data.sql"],
    ]

    conn: Optional[psycopg2.extensions.connection] = None
    try:
        conn = get_connection(
            host=args.host,
            port=args.port,
            dbname=args.dbname,
            user=args.user,
            password=args.password,
        )
        print(f"Connected to database")

        for candidates in migration_files:
            filepath: Optional[Path] = next(
                (sql_dir / name for name in candidates if (sql_dir / name).exists()),
                None,
            )

            if filepath is None:
                print(
                    f"  [!] Skipping {candidates[0]} — no matching file found in {sql_dir}",
                )
                continue

            run_sql_file(conn, filepath)

        print("Migration complete!")
    except psycopg2.OperationalError as exc:
        print(f"Failed to connect to database: {exc}")
        sys.exit(1)
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    main()
