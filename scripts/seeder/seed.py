#!/usr/bin/env python3
"""TCExam Faker Seeder — Main Entry Point.

Generates reproducible test data for a TCExam PostgreSQL database:
  - 2205 users (2200 students + 5 admins)
  - 5 modules, 20 subjects
  - 500 MCQ questions with 2000 answers
  - 10 test definitions with question links and group access

Usage:
    python seed.py --password SECRET
    python seed.py --host db.example.com --port 5432 --password SECRET
"""

import argparse
import random
import sys

from faker import Faker

from config import get_connection
from seeders.user_seeder import UserSeeder
from seeders.question_seeder import QuestionSeeder
from seeders.test_seeder import TestSeeder


def main() -> None:
    """Parse CLI arguments and run all seeders in order."""
    parser = argparse.ArgumentParser(
        description="Seed TCExam database with Faker-generated test data",
    )
    parser.add_argument(
        "--host",
        default="core.byannurcahyo.my.id",
        help="Database host (default: core.byannurcahyo.my.id)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=5000,
        help="Database port (default: 5000 — HAProxy)",
    )
    parser.add_argument(
        "--dbname",
        default="tcexam",
        help="Database name (default: tcexam)",
    )
    parser.add_argument(
        "--user",
        default="postgres",
        help="Database user (default: postgres)",
    )
    parser.add_argument(
        "--password",
        default=None,
        help="Database password (falls back to DB_PASSWORD env var)",
    )
    parser.add_argument(
        "--topology",
        default="ms-ring",
        help="Cluster topology label for logging (default: ms-ring)",
    )
    args = parser.parse_args()

    # Reproducible seeding with Indonesian locale
    random.seed(42)
    Faker.seed(42)

    conn = get_connection(
        host=args.host,
        port=args.port,
        dbname=args.dbname,
        user=args.user,
        password=args.password,
    )

    try:
        print(f"Seeding TCExam DB for topology: {args.topology}")
        print(f"  Target: {args.host}:{args.port}/{args.dbname}")
        print()

        UserSeeder(conn).seed()
        print()
        QuestionSeeder(conn).seed()
        print()
        TestSeeder(conn).seed()

        print()
        print("Seeding complete!")
    except Exception as exc:
        print(f"\nSeeding failed: {exc}", file=sys.stderr)
        sys.exit(1)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
