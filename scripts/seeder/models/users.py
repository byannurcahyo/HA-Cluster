"""Generate realistic TCExam user records using Faker."""

import os
import subprocess
from datetime import datetime, timezone
from typing import Any

from faker import Faker

fake = Faker("id_ID")  # Indonesian locale


def _php_password_hash(password: str) -> str:
    """Return a PHP-compatible password hash.

    TCExam verifies passwords using PHP ``password_verify``. To ensure seeded
    accounts can log in, generate hashes using PHP ``password_hash``.

    Args:
        password: Plain-text password string.

    Returns:
        Hash string compatible with ``password_verify``.
    """
    cmd: list[str] = [
        "php",
        "-r",
        "echo password_hash(getenv('SEEDER_PASSWORD'), PASSWORD_BCRYPT, ['cost' => 4]);",
    ]
    env: dict[str, str] = dict(os.environ)
    env["SEEDER_PASSWORD"] = password

    result = subprocess.run(
        cmd,
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    hashed = result.stdout.strip()
    if not hashed:
        raise RuntimeError("Failed to generate password hash using PHP")
    return hashed


def generate_users(
    num_students: int = 1000,
    num_admins: int = 5,
    default_password: str = "password123",
) -> list[dict[str, Any]]:
    """Generate a list of TCExam user dictionaries.

    Produces *num_students* student accounts (``user_level=1``) and
    *num_admins* administrator accounts (``user_level=10``).  Every user
    receives the same hashed default password so the test environment is
    easy to access.

    Args:
        num_students: Number of student records to create.
        num_admins: Number of admin records to create.
        default_password: Plain-text password hashed with PHP password_hash.

    Returns:
        A list of dicts, each representing one row for ``tce_users``.
    """
    password_hash: str = _php_password_hash(default_password)
    users: list[dict[str, Any]] = []
    reg_counter: int = 1

    # --- Admin accounts ---
    for i in range(num_admins):
        first: str = fake.first_name()
        last: str = fake.last_name()
        username: str = f"admin{i + 1}"
        users.append(
            {
                "user_name": username,
                "user_password": password_hash,
                "user_email": f"{username}@tcexam.local",
                "user_firstname": first,
                "user_lastname": last,
                "user_regnumber": f"REG{reg_counter:06d}",
                "user_level": 10,
                "user_ip": fake.ipv4(),
                "user_regdate": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        reg_counter += 1

    # --- Student accounts ---
    for i in range(num_students):
        first = fake.first_name()
        last = fake.last_name()
        username = f"student{i + 1}"
        users.append(
            {
                "user_name": username,
                "user_password": password_hash,
                "user_email": fake.unique.email(),
                "user_firstname": first,
                "user_lastname": last,
                "user_regnumber": f"REG{reg_counter:06d}",
                "user_level": 1,
                "user_ip": fake.ipv4(),
                "user_regdate": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        reg_counter += 1

    return users
