"""Seeder for tce_modules, tce_subjects, tce_questions, and tce_answers."""

from typing import Any

from models.questions_indonesia import (
    generate_answers_indonesia,
    generate_questions_indonesia,
)
from models.subjects import generate_modules, generate_subjects
from seeders.base_seeder import BaseSeeder


class QuestionSeeder(BaseSeeder):
    """Populate module, subject, question, and answer tables."""

    def seed(self) -> None:
        """Truncate and re-seed modules, subjects, questions, and answers.

        Creates 5 modules, 20 subjects (4 per module), 500 questions
        (25 per subject), and 2000 answers (4 per question).
        """
        print("  [*] Seeding questions & subjects...")

        # --- Truncate in dependency order ---
        for table in ("tce_answers", "tce_questions", "tce_subjects", "tce_modules"):
            self.truncate(table)

        # --- Modules ---
        modules: list[dict[str, Any]] = generate_modules(num_modules=5)
        module_ids: list[int] = []
        for mod in modules:
            self.cursor.execute(
                """
                INSERT INTO tce_modules (module_name, module_enabled, module_user_id)
                VALUES (%s, %s, %s)
                RETURNING module_id
                """,
                (mod["module_name"], mod["module_enabled"], 1),
            )
            row = self.cursor.fetchone()
            if row:
                module_ids.append(row[0])
        self.conn.commit()
        print(f"  [+] Inserted {len(module_ids)} modules")

        # --- Subjects ---
        subjects: list[dict[str, Any]] = generate_subjects(
            module_ids=module_ids,
            subjects_per_module=4,
        )
        subject_ids: list[int] = []
        for subj in subjects:
            self.cursor.execute(
                """
                INSERT INTO tce_subjects (
                    subject_name, subject_description,
                    subject_enabled, subject_module_id, subject_user_id
                ) VALUES (%s, %s, %s, %s, %s)
                RETURNING subject_id
                """,
                (
                    subj["subject_name"],
                    subj["subject_description"],
                    subj["subject_enabled"],
                    subj["subject_module_id"],
                    1,
                ),
            )
            row = self.cursor.fetchone()
            if row:
                subject_ids.append(row[0])
        self.conn.commit()
        print(f"  [+] Inserted {len(subject_ids)} subjects")

        # --- Questions ---
        questions: list[dict[str, Any]] = generate_questions_indonesia(
            subject_ids=subject_ids,
            questions_per_subject=25,
        )
        question_ids: list[int] = []
        for q in questions:
            self.cursor.execute(
                """
                INSERT INTO tce_questions (
                    question_subject_id, question_description,
                    question_explanation, question_type,
                    question_difficulty, question_enabled,
                    question_position, question_timer,
                    question_fullscreen, question_inline_answers,
                    question_auto_next
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING question_id
                """,
                (
                    q["question_subject_id"],
                    q["question_description"],
                    q["question_explanation"],
                    q["question_type"],
                    q["question_difficulty"],
                    q["question_enabled"],
                    q["question_position"],
                    q["question_timer"],
                    q["question_fullscreen"],
                    q["question_inline_answers"],
                    q["question_auto_next"],
                ),
            )
            row = self.cursor.fetchone()
            if row:
                question_ids.append(row[0])
        self.conn.commit()
        print(f"  [+] Inserted {len(question_ids)} questions")

        # --- Answers ---
        answers: list[dict[str, Any]] = generate_answers_indonesia(
            question_ids=question_ids,
            answers_per_question=4,
        )
        query: str = """
            INSERT INTO tce_answers (
                answer_question_id, answer_description,
                answer_explanation, answer_isright,
                answer_enabled, answer_position,
                answer_keyboard_key
            ) VALUES %s
        """
        data: list[tuple] = [
            (
                a["answer_question_id"],
                a["answer_description"],
                a["answer_explanation"],
                a["answer_isright"],
                a["answer_enabled"],
                a["answer_position"],
                a["answer_keyboard_key"],
            )
            for a in answers
        ]
        self.execute_batch(query, data)
        print(f"  [+] Inserted {len(data)} answers")
