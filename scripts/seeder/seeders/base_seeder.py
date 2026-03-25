"""Abstract base class for all TCExam database seeders."""

from abc import ABC, abstractmethod

import psycopg2
from psycopg2.extras import execute_values


class BaseSeeder(ABC):
    """Base seeder providing shared database helpers.

    Subclasses must implement the ``seed`` method to populate their
    respective tables.

    Args:
        conn: An open psycopg2 connection.
    """

    def __init__(self, conn: psycopg2.extensions.connection) -> None:
        self.conn: psycopg2.extensions.connection = conn
        self.cursor: psycopg2.extensions.cursor = conn.cursor()

    @abstractmethod
    def seed(self) -> None:
        """Run the seeding logic for this seeder."""
        pass

    def truncate(self, table_name: str) -> None:
        """Truncate a table, cascading to dependent tables.

        Args:
            table_name: Fully-qualified table name (e.g. ``tce_users``).
        """
        self.cursor.execute(f"TRUNCATE TABLE {table_name} RESTART IDENTITY CASCADE")
        self.conn.commit()

    def execute_batch(self, query: str, data: list) -> None:
        """Batch-insert rows using ``psycopg2.extras.execute_values``.

        Args:
            query: An INSERT statement with a ``%s`` placeholder for VALUES.
            data: A list of tuples to insert.
        """
        execute_values(self.cursor, query, data)
        self.conn.commit()
