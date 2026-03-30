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

    def execute_batch(self, query: str, data: list, chunk_size: int = 1000) -> int:
        """Batch-insert rows using ``psycopg2.extras.execute_values``.

        Splits large inserts into chunks to avoid statement size limits
        and to provide better error diagnostics.

        Args:
            query: An INSERT statement with a ``%s`` placeholder for VALUES.
            data: A list of tuples to insert.
            chunk_size: Number of rows per batch (default: 1000).

        Returns:
            Total number of rows inserted.
        """
        total_inserted = 0
        
        # Process data in chunks
        for i in range(0, len(data), chunk_size):
            chunk = data[i : i + chunk_size]
            try:
                execute_values(self.cursor, query, chunk)
                total_inserted += len(chunk)
            except Exception as e:
                self.conn.rollback()
                raise RuntimeError(
                    f"Batch insert failed at chunk {i//chunk_size}: {e}\n"
                    f"Sample data: {chunk[0] if chunk else 'empty'}"
                ) from e
        
        self.conn.commit()
        return total_inserted
