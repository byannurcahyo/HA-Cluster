"""Seeder for the tce_users table."""

from typing import Any

from models.users import generate_users
from seeders.base_seeder import BaseSeeder


class UserSeeder(BaseSeeder):
    """Populate ``tce_users`` with Faker-generated student and admin accounts."""

    def seed(self) -> None:
        """Truncate and re-seed the users table.

        Generates 2200 students and 5 admins (2205 total), then
        batch-inserts them into ``tce_users``.
        """
        print("  [*] Seeding users...")
        self.truncate("tce_users")

        users: list[dict[str, Any]] = generate_users(
            num_students=2200,
            num_admins=5,
        )

        query: str = """
            INSERT INTO tce_users (
                user_name, user_password, user_email,
                user_firstname, user_lastname, user_regnumber,
                user_level, user_ip, user_regdate
            ) VALUES %s
        """

        data: list[tuple] = [
            (
                u["user_name"],
                u["user_password"],
                u["user_email"],
                u["user_firstname"],
                u["user_lastname"],
                u["user_regnumber"],
                u["user_level"],
                u["user_ip"],
                u["user_regdate"],
            )
            for u in users
        ]

        self.execute_batch(query, data)
        print(f"  [+] Inserted {len(data)} users ({5} admins, {2200} students)")

        # Create default user group (group_id=1) if it doesn't exist
        print("  [*] Creating default user group...")
        self.cursor.execute("""
            INSERT INTO tce_user_groups (group_id, group_name)
            VALUES (1, 'Students')
            ON CONFLICT (group_id) DO NOTHING
        """)
        self.conn.commit()
        print("  [+] Default group created/verified")

        # Assign all students (user_level=1) to group 1 so they can see/take exams.
        # Tests are granted via tce_testgroups to group_id=1, so students must
        # be in that group or they won't see any available tests.
        print("  [*] Assigning students to group 1...")
        self.cursor.execute("TRUNCATE TABLE tce_usrgroups RESTART IDENTITY CASCADE")
        self.conn.commit()
        self.cursor.execute("""
            INSERT INTO tce_usrgroups (usrgrp_user_id, usrgrp_group_id)
            SELECT user_id, 1 FROM tce_users WHERE user_level = 1
        """)
        group_count = self.cursor.rowcount
        self.conn.commit()
        print(f"  [+] Assigned {group_count} students to group 1")
