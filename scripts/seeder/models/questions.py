"""Generate TCExam question and answer records using Faker."""

import random
from typing import Any

from faker import Faker

fake = Faker()


def generate_questions(
    subject_ids: list[int],
    questions_per_subject: int = 25,
) -> list[dict[str, Any]]:
    """Generate question records for ``tce_questions``.

    Each subject receives *questions_per_subject* single-choice MCQ
    questions (``question_type=1``) with random difficulty 1-5.

    Args:
        subject_ids: Database-assigned subject IDs.
        questions_per_subject: Number of questions per subject.

    Returns:
        A list of dicts with question fields.
    """
    questions: list[dict[str, Any]] = []

    for subj_id in subject_ids:
        for _ in range(questions_per_subject):
            questions.append(
                {
                    "question_subject_id": subj_id,
                    "question_description": fake.paragraph(nb_sentences=2),
                    "question_explanation": fake.sentence(),
                    "question_type": 1,
                    "question_difficulty": random.randint(1, 5),
                    "question_enabled": True,
                    "question_position": 0,
                    "question_timer": 0,
                    "question_fullscreen": False,
                    "question_inline_answers": False,
                    "question_auto_next": False,
                }
            )

    return questions


def generate_answers(
    question_ids: list[int],
    answers_per_question: int = 4,
) -> list[dict[str, Any]]:
    """Generate answer records for ``tce_answers``.

    Each question receives *answers_per_question* answers, exactly one of
    which is marked correct (``answer_isright=1``).

    Args:
        question_ids: Database-assigned question IDs.
        answers_per_question: Number of answer options per question.

    Returns:
        A list of dicts with answer fields.
    """
    answers: list[dict[str, Any]] = []

    for q_id in question_ids:
        correct_idx: int = random.randint(0, answers_per_question - 1)
        for idx in range(answers_per_question):
            answers.append(
                {
                    "answer_question_id": q_id,
                    "answer_description": fake.sentence(),
                    "answer_explanation": "",
                    "answer_isright": idx == correct_idx,
                    "answer_enabled": True,
                    "answer_position": idx + 1,
                    "answer_keyboard_key": None,
                }
            )

    return answers
