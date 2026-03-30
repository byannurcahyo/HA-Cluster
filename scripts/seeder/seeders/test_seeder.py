"""Seeder for tce_tests, subject-set links, and test groups."""

from typing import Any

from models.tests import (
    generate_test_groups,
    generate_test_subjects,
    generate_test_users,
    generate_tests,
)
from seeders.base_seeder import BaseSeeder


class TestSeeder(BaseSeeder):
    """Populate test definition and linking tables."""

    def seed(self) -> None:
        """Truncate and re-seed tests, subject links, and test-group grants.

        Creates 10 tests, links each to random subject subsets,
        grants access to group 1, and pre-registers all students for all tests.
        """
        print("  [*] Seeding tests...")

        # --- Truncate in dependency order ---
        for table in ("tce_tests_users", "tce_testgroups", "tce_test_subjects", "tce_test_subject_set", "tce_tests"):
            self.truncate(table)

        # --- Fetch existing subject IDs ---
        self.cursor.execute("SELECT subject_id FROM tce_subjects")
        subject_ids: list[int] = [row[0] for row in self.cursor.fetchall()]

        if not subject_ids:
            print("  [!] No subjects found — run QuestionSeeder first.")
            return

        # --- Fetch existing student user IDs (user_level=1) ---
        self.cursor.execute("SELECT user_id FROM tce_users WHERE user_level = 1")
        user_ids: list[int] = [row[0] for row in self.cursor.fetchall()]

        if not user_ids:
            print("  [!] No students found — run UserSeeder first.")
            return

        # --- Tests ---
        tests: list[dict[str, Any]] = generate_tests(num_tests=10)
        test_ids: list[int] = []
        for t in tests:
            self.cursor.execute(
                """
                INSERT INTO tce_tests (
                    test_name, test_description,
                    test_begin_time, test_end_time,
                    test_duration_time, test_ip_range,
                    test_results_to_users, test_report_to_users,
                    test_score_right, test_score_wrong, test_score_unanswered,
                    test_max_score, test_user_id, test_score_threshold,
                    test_random_questions_select, test_random_questions_order,
                    test_questions_order_mode,
                    test_random_answers_select, test_random_answers_order,
                    test_answers_order_mode,
                    test_comment_enabled, test_menu_enabled,
                    test_noanswer_enabled, test_mcma_radio,
                    test_repeatable, test_mcma_partial_score,
                    test_logout_on_timeout
                ) VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s
                )
                RETURNING test_id
                """,
                (
                    t["test_name"],
                    t["test_description"],
                    t["test_begin_time"],
                    t["test_end_time"],
                    t["test_duration_time"],
                    t["test_ip_range"],
                    t["test_results_to_users"],
                    t["test_report_to_users"],
                    t["test_score_right"],
                    t["test_score_wrong"],
                    t["test_score_unanswered"],
                    t["test_max_score"],
                    1,
                    t["test_score_threshold"],
                    t["test_random_questions_select"],
                    t["test_random_questions_order"],
                    t["test_questions_order_mode"],
                    t["test_random_answers_select"],
                    t["test_random_answers_order"],
                    t["test_answers_order_mode"],
                    t["test_comment_enabled"],
                    t["test_menu_enabled"],
                    t["test_noanswer_enabled"],
                    t["test_mcma_radio"],
                    t["test_repeatable"],
                    t["test_mcma_partial_score"],
                    t["test_logout_on_timeout"],
                ),
            )
            row = self.cursor.fetchone()
            if row:
                test_ids.append(row[0])
        self.conn.commit()
        print(f"  [+] Inserted {len(test_ids)} tests")

        # --- Subject sets per test ---
        subset_ids: list[int] = []
        for test_id in test_ids:
            self.cursor.execute(
                """
                INSERT INTO tce_test_subject_set (
                    tsubset_test_id, tsubset_type, tsubset_difficulty,
                    tsubset_quantity, tsubset_answers
                ) VALUES (%s, %s, %s, %s, %s)
                RETURNING tsubset_id
                """,
                (test_id, 1, 1, 20, 4),
            )
            row = self.cursor.fetchone()
            if row:
                subset_ids.append(row[0])
        self.conn.commit()
        print(f"  [+] Created {len(subset_ids)} subject sets")

        # --- Test-subject links ---
        links: list[dict[str, Any]] = generate_test_subjects(
            subset_ids=subset_ids,
            subject_ids=subject_ids,
            subjects_per_test=4,
        )
        link_query: str = """
            INSERT INTO tce_test_subjects (
                subjset_tsubset_id, subjset_subject_id
            ) VALUES %s
        """
        link_data: list[tuple] = [
            (lnk["subjset_tsubset_id"], lnk["subjset_subject_id"])
            for lnk in links
        ]
        self.execute_batch(link_query, link_data)
        print(f"  [+] Linked {len(link_data)} subject-set mappings")

        # --- Test-group grants ---
        groups: list[dict[str, Any]] = generate_test_groups(
            test_ids=test_ids,
            group_id=1,
        )
        group_query: str = """
            INSERT INTO tce_testgroups (
                tstgrp_test_id, tstgrp_group_id
            ) VALUES %s
        """
        group_data: list[tuple] = [
            (g["tstgrp_test_id"], g["tstgrp_group_id"])
            for g in groups
        ]
        self.execute_batch(group_query, group_data)
        print(f"  [+] Granted group access for {len(group_data)} tests")

        # --- Pre-register students for all tests ---
        # TCExam 16.x requires users to be pre-registered before starting exams
        print("  [*] Pre-registering students for tests...")
        test_users: list[dict[str, Any]] = generate_test_users(
            test_ids=test_ids,
            user_ids=user_ids,
        )
        user_query: str = """
            INSERT INTO tce_tests_users (
                testuser_test_id, testuser_user_id,
                testuser_status, testuser_creation_time
            ) VALUES %s
            ON CONFLICT (testuser_test_id, testuser_user_id, testuser_status)
            DO NOTHING
        """
        user_data: list[tuple] = [
            (
                u["testuser_test_id"],
                u["testuser_user_id"],
                u["testuser_status"],
                u["testuser_creation_time"],
            )
            for u in test_users
        ]
        inserted = self.execute_batch(user_query, user_data)
        if inserted != len(user_data):
            print(
                f"  [!] WARNING: Expected {len(user_data)} registrations but only {inserted} were inserted"
            )
        print(f"  [+] Pre-registered {inserted} student-test combinations")
