"""Database connection configuration for TCExam seeder."""

import os
from typing import Optional

import psycopg2


# Default connection parameters
DEFAULT_HOST: str = "core.byannurcahyo.my.id"
DEFAULT_PORT: int = 5000
DEFAULT_DBNAME: str = "tcexam"
DEFAULT_USER: str = "postgres"


def get_connection(
    host: Optional[str] = None,
    port: Optional[int] = None,
    dbname: Optional[str] = None,
    user: Optional[str] = None,
    password: Optional[str] = None,
) -> psycopg2.extensions.connection:
    """Create and return a psycopg2 database connection.

    Parameters are resolved in order of precedence:
    1. Explicit function arguments
    2. Environment variables (DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD)
    3. Module-level defaults

    Args:
        host: Database hostname.
        port: Database port.
        dbname: Database name.
        user: Database user.
        password: Database password.

    Returns:
        A psycopg2 connection object.

    Raises:
        psycopg2.OperationalError: If the connection cannot be established.
    """
    resolved_host: str = host or os.environ.get("DB_HOST", DEFAULT_HOST)
    resolved_port: int = port or int(os.environ.get("DB_PORT", str(DEFAULT_PORT)))
    resolved_dbname: str = dbname or os.environ.get("DB_NAME", DEFAULT_DBNAME)
    resolved_user: str = user or os.environ.get("DB_USER", DEFAULT_USER)
    resolved_password: Optional[str] = password or os.environ.get("DB_PASSWORD")

    conn = psycopg2.connect(
        host=resolved_host,
        port=resolved_port,
        dbname=resolved_dbname,
        user=resolved_user,
        password=resolved_password,
    )
    conn.autocommit = False
    return conn
