"""Generate TCExam test definition records using Faker."""

import random
from datetime import datetime, timedelta, timezone
from typing import Any

from faker import Faker

fake = Faker()


def generate_tests(num_tests: int = 10) -> list[dict[str, Any]]:
    """Generate test definition records for ``tce_tests``.

    Each test spans 90 days from now, lasts 1 hour, and uses sensible
    TCExam defaults.

    Args:
        num_tests: Number of test definitions to create.

    Returns:
        A list of dicts with test fields.
    """
    now: datetime = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1)
    end: datetime = now + timedelta(days=180)
    tests: list[dict[str, Any]] = []

    for i in range(num_tests):
        tests.append(
            {
                "test_name": f"Exam {i + 1}: {fake.catch_phrase()}",
                "test_description": fake.paragraph(nb_sentences=2),
                "test_begin_time": now.strftime("%Y-%m-%d %H:%M:%S"),
                "test_end_time": end.strftime("%Y-%m-%d %H:%M:%S"),
                "test_duration_time": 3600,
                "test_ip_range": "*.*.*.*",
                "test_results_to_users": True,
                "test_report_to_users": True,
                "test_score_right": 1,
                "test_score_wrong": 0,
                "test_score_unanswered": 0,
                "test_max_score": 100,
                "test_score_threshold": 60,
                "test_random_questions_select": True,
                "test_random_questions_order": True,
                "test_questions_order_mode": 0,
                "test_random_answers_select": True,
                "test_random_answers_order": True,
                "test_answers_order_mode": 0,
                "test_comment_enabled": True,
                "test_menu_enabled": True,
                "test_noanswer_enabled": True,
                "test_mcma_radio": False,
                "test_repeatable": 0,
                "test_mcma_partial_score": True,
                "test_logout_on_timeout": False,
            }
        )

    return tests


def generate_test_subjects(
    subset_ids: list[int],
    subject_ids: list[int],
    subjects_per_test: int = 4,
) -> list[dict[str, Any]]:
    """Link questions to tests via ``tce_test_subjects``.

    Each subject-set receives up to *subjects_per_test* randomly selected
    subjects from the available pool (without replacement within a set).

    Args:
        subset_ids: Database-assigned subject-set IDs.
        subject_ids: All available subject IDs.
        subjects_per_test: Number of subjects to attach per set.

    Returns:
        A list of dicts with test-subject linking fields.
    """
    links: list[dict[str, Any]] = []

    for subset_id in subset_ids:
        selected: list[int] = random.sample(
            subject_ids,
            min(subjects_per_test, len(subject_ids)),
        )
        for subject_id in selected:
            links.append(
                {
                    "subjset_tsubset_id": subset_id,
                    "subjset_subject_id": subject_id,
                }
            )

    return links


def generate_test_groups(
    test_ids: list[int],
    group_id: int = 1,
) -> list[dict[str, Any]]:
    """Grant group access to tests via ``tce_testgroups``.

    Args:
        test_ids: Database-assigned test IDs.
        group_id: Group to grant access to (default: 1).

    Returns:
        A list of dicts with test-group linking fields.
    """
    groups: list[dict[str, Any]] = []

    for t_id in test_ids:
        groups.append(
            {
                "tstgrp_test_id": t_id,
                "tstgrp_group_id": group_id,
            }
        )

    return groups


def generate_test_users(
    test_ids: list[int],
    user_ids: list[int],
) -> list[dict[str, Any]]:
    """Pre-register users for tests via ``tce_tests_users``.

    TCExam 16.x requires users to be pre-registered for tests before they
    can start an exam. This function creates test_users records with
    testuser_status=0 (not started) for all user-test combinations.

    Args:
        test_ids: Database-assigned test IDs.
        user_ids: Database-assigned user IDs (students only).

    Returns:
        A list of dicts with test-user registration fields.
    """
    now: datetime = datetime.now(timezone.utc).replace(tzinfo=None)
    registrations: list[dict[str, Any]] = []

    for test_id in test_ids:
        for user_id in user_ids:
            registrations.append(
                {
                    "testuser_test_id": test_id,
                    "testuser_user_id": user_id,
                    "testuser_status": 0,  # 0 = not started, 1 = in progress, 3 = locked
                    "testuser_creation_time": now.strftime("%Y-%m-%d %H:%M:%S"),
                }
            )

    return registrations
